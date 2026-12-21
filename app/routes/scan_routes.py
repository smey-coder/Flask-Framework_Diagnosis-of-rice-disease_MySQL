import re
from datetime import datetime
from difflib import SequenceMatcher
from types import SimpleNamespace
from flask import Blueprint, render_template, request, jsonify, session, url_for, redirect, flash
from flask_login import login_required, current_user
from extensions import db, csrf
from app.models.diseases import DiseaseTable
from app.models.diagnosis_history import DiagnosisHistoryTable
from app.models.rules import RulesTable
from app.models.rule_conditions import RuleConditionsTable
from app.models.symptoms import SymptomsTable
from app.services.diagnosis_service import DiagnosisService
from app.services.scan_ai.scan_service import start_loader, get_status, diagnose_images

scan_bp = Blueprint("scan", __name__, url_prefix="/scan")

MAX_SCAN_CONF = 0.90  # ពិដានភាគរយស្កេនខ្ពស់បំផុត 90%


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _match_disease_in_db(ai_name: str, all_diseases: list):
    """ផ្គូផ្គងឈ្មោះជំងឺពី AI ដោយស្វ័យប្រវត្តិជាមួយ name_kh និង name_eng ក្នុង tbl_diseases"""
    if not ai_name:
        return None

    parts = [
        _normalize_text(p)
        for p in re.split(r"\s*[-/|()]\s*", ai_name)
        if _normalize_text(p)
    ]
    full_ai = _normalize_text(ai_name)

    best_disease = None
    best_score = 0.0

    for d in all_diseases:
        db_candidates = [
            _normalize_text(getattr(d, "name_kh", "")),
            _normalize_text(getattr(d, "name_eng", "")),
        ]
        db_candidates = [c for c in db_candidates if c]

        score = 0.0
        for db_name in db_candidates:
            if db_name == full_ai or db_name in parts:
                score = max(score, 1.0)
            elif db_name in full_ai or any(p in db_name or db_name in p for p in parts if len(p) >= 3):
                score = max(score, 0.90)
            else:
                for p in parts:
                    ratio = SequenceMatcher(None, p, db_name).ratio()
                    if ratio > score:
                        score = ratio

        if score > best_score:
            best_score = score
            best_disease = d

    return best_disease if best_score >= 0.72 else None


def _get_disease_symptom_ids_from_db(disease_id: int) -> list:
    """ទាញបញ្ជី symptom_id ពិតរបស់ជំងឺពី tbl_rules និង tbl_rule_conditions ក្នុង MySQL"""
    q = RulesTable.query.filter_by(disease_id=disease_id)
    if hasattr(RulesTable, "is_active"):
        q = q.filter_by(is_active=True)
    rules = q.order_by(RulesTable.id.asc()).all()
    if not rules:
        return []

    rule_ids = [r.id for r in rules]
    conds = (
        RuleConditionsTable.query
        .filter(RuleConditionsTable.rule_id.in_(rule_ids))
        .order_by(RuleConditionsTable.id.asc())
        .all()
    )

    seen = set()
    symptom_ids = []
    for c in conds:
        sid = getattr(c, "symptom_id", None)
        if sid and int(sid) not in seen:
            seen.add(int(sid))
            symptom_ids.append(int(sid))
    return symptom_ids


def _infer_matching_symptoms(disease_id: int, ai_conf: float):
    """
    យកភាគរយ AI (<= 90%) ទៅគណនាជាមួយ DiagnosisService.infer()
    ដើម្បីរកសំណុំ symptom_id ពិតក្នុង MySQL ដែលមាន CF ជិតនឹងភាគរយ AI បំផុត
    """
    target_cf = min(max(float(ai_conf), 0.0), MAX_SCAN_CONF)
    all_sids = _get_disease_symptom_ids_from_db(disease_id)
    if not all_sids:
        return [], target_cf

    best_sids = None
    best_cf = None
    best_diff = 999.0

    # សាកល្បងសំណុំរោគសញ្ញាពី 1 រហូតដល់គ្រប់រោគសញ្ញា ដើម្បីរកចំណុចដែល CF ត្រូវនឹង AI % បំផុត
    for k in range(1, len(all_sids) + 1):
        subset = all_sids[:k]
        try:
            conclusions, _, _ = DiagnosisService.infer(subset)
        except Exception as e:
            print(f"[ScanAI Infer Error]: {e}")
            continue

        if disease_id in conclusions:
            inferred_cf = min(float(conclusions[disease_id].get("certainty", 0.0)), MAX_SCAN_CONF)
            diff = abs(inferred_cf - target_cf)
            if diff < best_diff:
                best_diff = diff
                best_sids = subset
                best_cf = inferred_cf

    # បើគ្មានសំណុំណាបាញ់ច្បាប់ចេញ (ឧ. ច្បាប់ទាមទាររោគសញ្ញាតាមសមាមាត្រ) យកតាមសមាមាត្រ AI %
    if not best_sids:
        count = max(1, min(len(all_sids), round(len(all_sids) * target_cf)))
        best_sids = all_sids[:count]
        best_cf = target_cf

    return best_sids, min(float(best_cf), MAX_SCAN_CONF)


def _format_symptom_names(symptom_ids: list) -> list:
    if not symptom_ids:
        return []
    rows = SymptomsTable.query.filter(SymptomsTable.id.in_(symptom_ids)).all()
    smap = {
        s.id: (f"{s.name_kh} ({s.name_eng})" if s.name_eng else s.name_kh)
        for s in rows
    }
    return [smap[sid] for sid in symptom_ids if sid in smap]


def _serialize_treatment(t):
    if not t:
        return None
    if isinstance(t, dict):
        return {
            "method": t.get("method", ""),
            "min_cf": float(t.get("min_cf") or 0),
            "active_ingredient": t.get("active_ingredient", "N/A"),
            "phi_days": t.get("phi_days", "N/A"),
            "safety_precautions": t.get("safety_precautions", ""),
        }
    return {
        "method": getattr(t, "method", "") or "",
        "min_cf": float(getattr(t, "min_cf", 0) or 0),
        "active_ingredient": getattr(t, "active_ingredient", "N/A") or "N/A",
        "phi_days": getattr(t, "phi_days", "N/A") or "N/A",
        "safety_precautions": getattr(t, "safety_precautions", "") or "",
    }


def _disease_image_url(disease):
    img = getattr(disease, "image", None)
    if not img:
        return None
    if "http://" in img or "https://" in img:
        return img
    return url_for("static", filename=f"images/diseases/{img}")


def _save_history_safe(disease_id: int, certainty: float, symptom_ids: list, monitoring_id):
    """រក្សាទុកប្រវត្តិវិនិច្ឆ័យ + symptom_id ពិតចូល tbl_diagnosis_history ដូច user_routes.py"""
    selected_str = ",".join(str(sid) for sid in symptom_ids)
    for mon_id in (monitoring_id, None) if monitoring_id is not None else (None,):
        try:
            history = DiagnosisHistoryTable(
                user_id=current_user.id,
                user_name=current_user.username,
                disease_id=disease_id,
                confidence=round(float(certainty), 4),
                monitoring_id=mon_id,
                selected_symptoms=selected_str,
                status="Completed",
            )
            db.session.add(history)
            db.session.commit()
            return history.id
        except Exception as e:
            db.session.rollback()
            print(f"[ScanAI History Save Error (monitoring_id={mon_id})]: {e}")
    return None


def _enrich_disease_item(ai_name: str, ai_prob: float, all_diseases: list, monitoring_id, save_history: bool = True):
    """គណនារោគសញ្ញាពិតពី MySQL និងទាញការព្យាបាល/ការបង្ការពី DiagnosisService ទាំងស្រុង"""
    capped_ai_prob = min(float(ai_prob), MAX_SCAN_CONF)
    payload = {
        "name": ai_name,
        "conf": capped_ai_prob,
        "matched_symptoms": [],
        "symptom_ids": [],
    }

    disease = _match_disease_in_db(ai_name, all_diseases)
    if not disease:
        return payload

    # 1. គណនារករោគសញ្ញាពិតក្នុង MySQL តាម % AI (<= 90%)
    symptom_ids, final_cf = _infer_matching_symptoms(disease.id, capped_ai_prob)
    symptom_names = _format_symptom_names(symptom_ids)

    # 2. រក្សាទុកចូល tbl_diagnosis_history ដោយដាក់ symptom_id ពិត
    diagnosis_id = (
        _save_history_safe(disease.id, final_cf, symptom_ids, monitoring_id)
        if save_history
        else None
    )

    # 3. ទាញការណែនាំព្យាបាលផ្ទាល់ពី DiagnosisService
    rec_data = None
    rec_treat = None
    try:
        rec = DiagnosisService.get_treatment_recommendation(
            disease_id=disease.id,
            certainty=final_cf,
        )
        if isinstance(rec, dict):
            rec_data = {
                "message": rec.get("message", ""),
                "warning": rec.get("warning", ""),
            }
            rec_treat = _serialize_treatment(rec.get("treatment"))
    except Exception as e:
        print(f"[ScanAI Recommendation Error]: {e}")

    explain_url = (
        url_for("scan.scan_explain", diagnosis_id=diagnosis_id)
        if diagnosis_id
        else url_for(
            "scan.scan_explain_by_disease",
            disease_id=disease.id,
            conf=round(final_cf, 4),
            sids=",".join(str(x) for x in symptom_ids),
        )
    )

    payload.update({
        "disease_id": disease.id,
        "diagnosis_id": diagnosis_id,
        "conf": final_cf,
        "ai_conf": capped_ai_prob,
        "name_kh": getattr(disease, "name_kh", "") or ai_name,
        "name_eng": getattr(disease, "name_eng", "") or "",
        "severity_level": getattr(disease, "severity_level", "") or "",
        "explanation": getattr(disease, "description", "") or getattr(disease, "explanation", "") or "",
        "db_image": _disease_image_url(disease),
        "symptom_ids": symptom_ids,
        "matched_symptoms": symptom_names,
        "recommendation": rec_data,
        "recommended_treatment": rec_treat,
        "explain_url": explain_url,
        "treatment_url": url_for("user.disease_treatment", disease_id=disease.id),
        "prevention_url": url_for("user.disease_prevention", disease_id=disease.id),
    })
    return payload


@scan_bp.route("/")
@login_required
def scan_page():
    start_loader()
    return render_template("diagnosis_page/scan_ai.html")


@scan_bp.route("/api/status", methods=["GET"])
@login_required
def api_status():
    start_loader()
    return jsonify(get_status())


@scan_bp.route("/api/diagnose", methods=["POST"])
@login_required
@csrf.exempt
def api_diagnose():
    mode = request.form.get("mode", "balanced")
    files = request.files.getlist("images")
    if not files:
        return jsonify(error="សូមជ្រើសរើសរូបភាពយ៉ាងតិច ១ សន្លឹក"), 400

    results, error, status_code = diagnose_images(files, mode=mode)
    if error:
        return jsonify(error=error), status_code

    all_diseases = DiseaseTable.query.filter_by(is_active=True).all()
    monitoring_id = session.get("monitoring_id")

    for r in results:
        if not r.get("ok"):
            continue

        # ករណីស្រូវមានសុខភាពល្អ (មិនមែនជំងឺ)
        if not r.get("is_healthy"):
            primary = _enrich_disease_item(
                ai_name=r.get("name", ""),
                ai_prob=float(r.get("conf", 0.0)),
                all_diseases=all_diseases,
                monitoring_id=monitoring_id,
                save_history=True,
            )
            r.update(primary)

        # ជំងឺដែលអាចស្រដៀង (ទាញតែជំងឺពិតដែលមានក្នុង tbl_diseases)
        similar_cards = []
        for s in r.get("similar", []):
            s_prob = min(float(s.get("prob", 0.0)), MAX_SCAN_CONF)
            if s_prob < 0.05:
                continue
            sim_item = _enrich_disease_item(
                ai_name=s.get("name", ""),
                ai_prob=s_prob,
                all_diseases=all_diseases,
                monitoring_id=monitoring_id,
                save_history=True,
            )
            if sim_item.get("disease_id"):
                sim_item["is_similar"] = True
                similar_cards.append(sim_item)

        r["similar_cards"] = similar_cards

    return jsonify(results=results), 200


@scan_bp.route("/explain/<int:diagnosis_id>")
@login_required
def scan_explain(diagnosis_id):
    """បើកទំព័រ user_page/explain.html ដោយគណនារោគសញ្ញា និង Rule Application ផ្ទាល់ពី MySQL"""
    diagnosis = DiagnosisHistoryTable.query.filter_by(
        id=diagnosis_id,
        user_id=current_user.id,
    ).first()
    if not diagnosis:
        flash("រកមិនឃើញប្រវត្តិវិនិច្ឆ័យនេះទេ។", "warning")
        return redirect(url_for("user.diagnosis_input"))

    disease = DiseaseTable.query.get_or_404(diagnosis.disease_id)
    certainty = min(float(diagnosis.confidence or 0.0), MAX_SCAN_CONF)

    symptom_ids = [
        int(x.strip())
        for x in (diagnosis.selected_symptoms or "").split(",")
        if x.strip().isdigit()
    ]
    if not symptom_ids:
        symptom_ids, _ = _infer_matching_symptoms(disease.id, certainty)

    selected_symptoms = _format_symptom_names(symptom_ids)

    logs = []
    if symptom_ids:
        try:
            _, rule_trace, _ = DiagnosisService.infer(symptom_ids)
            logs = DiagnosisService.explain_disease(disease.id, rule_trace) or []
            session["selected_symptoms"] = symptom_ids
            session["rule_trace"] = rule_trace
        except Exception as e:
            print(f"[ScanAI Explain Infer Error]: {e}")

    overall_cf = min(float(logs[-1]["cf_after"]), MAX_SCAN_CONF) if logs else certainty
    certainty_percent = round(overall_cf * 100, 2)

    treatments = DiagnosisService.treatment_disease(
        disease_id=disease.id,
        certainty=overall_cf,
    )
    preventions = DiagnosisService.prevention_disease(
        disease_id=disease.id,
        include_general=True,
    )

    return render_template(
        "user_page/explain.html",
        disease=disease,
        diagnosis=diagnosis,
        logs=logs,
        treatments=treatments,
        preventions=preventions,
        selected_symptoms=selected_symptoms,
        certainty=overall_cf,
        certainty_percent=certainty_percent,
        user=current_user,
    )


@scan_bp.route("/explain/disease/<int:disease_id>")
@login_required
def scan_explain_by_disease(disease_id):
    disease = DiseaseTable.query.get_or_404(disease_id)
    certainty = min(max(request.args.get("conf", default=0.0, type=float), 0.0), MAX_SCAN_CONF)
    sids_raw = request.args.get("sids", "")

    symptom_ids = [int(x.strip()) for x in sids_raw.split(",") if x.strip().isdigit()]
    if not symptom_ids:
        symptom_ids, _ = _infer_matching_symptoms(disease.id, certainty)

    selected_symptoms = _format_symptom_names(symptom_ids)

    logs = []
    if symptom_ids:
        try:
            _, rule_trace, _ = DiagnosisService.infer(symptom_ids)
            logs = DiagnosisService.explain_disease(disease.id, rule_trace) or []
            session["selected_symptoms"] = symptom_ids
            session["rule_trace"] = rule_trace
        except Exception as e:
            print(f"[ScanAI Explain Fallback Error]: {e}")

    overall_cf = min(float(logs[-1]["cf_after"]), MAX_SCAN_CONF) if logs else certainty
    certainty_percent = round(overall_cf * 100, 2)

    diagnosis = SimpleNamespace(
        id=0,
        disease_id=disease.id,
        confidence=overall_cf,
        created_at=datetime.now(),
        status="Completed",
    )
    treatments = DiagnosisService.treatment_disease(
        disease_id=disease.id,
        certainty=overall_cf,
    )
    preventions = DiagnosisService.prevention_disease(
        disease_id=disease.id,
        include_general=True,
    )

    return render_template(
        "user_page/explain.html",
        disease=disease,
        diagnosis=diagnosis,
        logs=logs,
        treatments=treatments,
        preventions=preventions,
        selected_symptoms=selected_symptoms,
        certainty=overall_cf,
        certainty_percent=certainty_percent,
        user=current_user,
    )