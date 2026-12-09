from flask import Blueprint, render_template, request, jsonify, session, url_for, redirect, flash
from flask_login import login_required, current_user
from extensions import db, csrf
from app.models.diseases import DiseaseTable
from app.models.diagnosis_history import DiagnosisHistoryTable
from app.services.diagnosis_service import DiagnosisService
from app.services.scan_ai.scan_service import start_loader, get_status, diagnose_images

scan_bp = Blueprint("scan", __name__, url_prefix="/scan")

# ពាក្យគន្លឹះផ្គូផ្គងឈ្មោះជំងឺពី AI ជាមួយ tbl_diseases ក្នុង MySQL
DISEASE_MATCH_KEYWORDS = [
    ("blast", ["ប្លាស", "ប្លាស់", "blast", "blas"], ["ប្លាស", "ប្លាស់", "blast", "blas"]),
    ("brownspot", ["អុចត្នោត", "brown spot", "brownspot"], ["អុចត្នោត", "brown"]),
    ("blb", ["បាក់តេរី", "blb", "bacterial"], ["បាក់តេរី", "bacterial", "blb"]),
    ("bakanae", ["ខ្ពស់ដើម", "ឈ្មោល", "bakanae"], ["ខ្ពស់ដើម", "ឈ្មោល", "bakanae"]),
    ("sheathrot", ["រលួយស្រទាប់", "sheath rot", "sheathrot"], ["រលួយស្រទាប់", "sheath rot"]),
    ("sheathblight", ["រលាកស្រទាប់", "sheath blight", "sheathblight"], ["រលាកស្រទាប់", "sheath blight"]),
    ("falsesmut", ["ក្លែងក្លាយ", "ដុំលឿង", "false smut", "falsesmut", "ធ្យូង", "smut"], ["ក្លែងក្លាយ", "ដុំលឿង", "ធ្យូង", "គ្រាប់លឿង", "false smut", "smut"]),
    ("alternaria", ["អាល់ទែណា", "alternaria"], ["អាល់ទែណា", "alternaria"]),
]

FALLBACK_CARE = {
    "falsesmut": {
        "treatment": [
            "ប្រមូល និងដកកួរស្រូវដែលមានដុំលឿង/ខ្មៅចេញពីស្រែ ហើយដុតចោល ដើម្បីកុំឱ្យម្សៅផ្សិតហើរឆ្លងបន្ត។",
            "ប្រើថ្នាំកម្ចាត់ផ្សិតដែលមានសារធាតុសកម្ម Propiconazole, Azoxystrobin ឬ Copper hydroxide នៅដំណាក់កាលស្រូវជិតចេញកួរ (តាមការណែនាំអ្នកជំនាញ)។",
        ],
        "prevention": [
            "ប្រើពូជស្រូវស្អាត គ្មានមេរោគ និងធន់នឹងជំងឺ។",
            "ជៀសវាងការដាក់ជីអាសូត (ជីអ៊ុយរ៉េ) លើសកម្រិត ជាពិសេសនៅដំណាក់កាលស្រូវផើម។",
            "គ្រប់គ្រងទឹកក្នុងស្រែឱ្យបានល្អ កុំឱ្យសើមខ្លាំងជាប់រហូតនៅពេលស្រូវចេញកួរ។",
        ],
    },
    "default": {
        "treatment": [
            "ពិនិត្យផ្ទៀងផ្ទាត់រោគសញ្ញាលើស្លឹក ឬដើមស្រូវបន្ថែម ហើយពិគ្រោះជាមួយអ្នកជំនាញកសិកម្មមុនប្រើថ្នាំគីមី។",
            "ដកដើម ឬស្លឹកដែលឆ្លងជំងឺធ្ងន់ធ្ងរចេញពីស្រែ ដើម្បីកាត់បន្ថយការរីករាលដាល។",
        ],
        "prevention": [
            "សម្អាតស្មៅ និងកាកសំណល់ជញ្ជ្រាំងក្រោយប្រមូលផល។",
            "ដាក់ជីឱ្យមានតុល្យភាព (N-P-K) និងគ្រប់គ្រងកម្រិតទឹកក្នុងស្រែឱ្យបានសមស្រប។",
        ],
    },
}


def _detect_ai_key(ai_name: str):
    low_ai = (ai_name or "").lower()
    for key, ai_kws, _ in DISEASE_MATCH_KEYWORDS:
        if any(k in low_ai for k in ai_kws):
            return key
    return None


def _match_disease_in_db(ai_name: str, all_diseases: list):
    low_ai = (ai_name or "").lower()
    target_kws = []
    for _, ai_kws, db_kws in DISEASE_MATCH_KEYWORDS:
        if any(k in low_ai for k in ai_kws):
            target_kws = db_kws
            break

    for d in all_diseases:
        db_text = f"{getattr(d, 'name_kh', '') or ''} {getattr(d, 'name_eng', '') or ''}".lower()
        if target_kws and any(k in db_text for k in target_kws):
            return d
        if low_ai and (low_ai in db_text or (getattr(d, "name_kh", "") and getattr(d, "name_kh", "").lower() in low_ai)):
            return d
    return None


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


def _enrich_disease_item(ai_name: str, prob: float, sym_list: list, all_diseases: list, monitoring_id, save_history: bool = True):
    """ផ្គូផ្គងជំងឺជាមួយ MySQL ទាញការណែនាំ និងបង្កើត Link ប៊ូតុងទាំង ៣"""
    ai_key = _detect_ai_key(ai_name)
    care = FALLBACK_CARE.get(ai_key, FALLBACK_CARE["default"])

    payload = {
        "name": ai_name,
        "conf": float(prob),
        "sym": sym_list or [],
        "fallback_treatment": care["treatment"],
        "fallback_prevention": care["prevention"],
    }

    disease = _match_disease_in_db(ai_name, all_diseases)
    if not disease:
        return payload

    certainty = float(prob)
    diagnosis_id = None

    if save_history:
        try:
            history = DiagnosisHistoryTable(
                user_id=current_user.id,
                user_name=current_user.username,
                disease_id=disease.id,
                confidence=certainty,
                monitoring_id=monitoring_id,
                selected_symptoms="AI Photo Scan",
                status="Completed",
            )
            db.session.add(history)
            db.session.commit()
            diagnosis_id = history.id

            scan_syms = session.get("scan_ai_syms", {})
            scan_syms[str(diagnosis_id)] = sym_list or []
            session["scan_ai_syms"] = scan_syms
        except Exception as e:
            db.session.rollback()
            print(f"[ScanAI History Save Error]: {e}")

    rec_data = None
    rec_treat = None
    try:
        rec = DiagnosisService.get_treatment_recommendation(
            disease_id=disease.id,
            certainty=certainty,
        )
        if isinstance(rec, dict):
            rec_data = {
                "message": rec.get("message", ""),
                "warning": rec.get("warning", ""),
            }
            rec_treat = _serialize_treatment(rec.get("treatment"))
    except Exception as e:
        print(f"[ScanAI Recommendation Error]: {e}")

    payload.update({
        "disease_id": disease.id,
        "diagnosis_id": diagnosis_id,
        "name_kh": getattr(disease, "name_kh", "") or ai_name,
        "name_eng": getattr(disease, "name_eng", "") or "",
        "severity_level": getattr(disease, "severity_level", "") or "",
        "explanation": getattr(disease, "description", "") or getattr(disease, "explanation", "") or "",
        "db_image": _disease_image_url(disease),
        "recommendation": rec_data,
        "recommended_treatment": rec_treat,
        "explain_url": url_for("scan.scan_explain", diagnosis_id=diagnosis_id) if diagnosis_id else None,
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

    all_diseases = DiseaseTable.query.all()
    monitoring_id = session.get("monitoring_id")

    for r in results:
        if not r.get("ok"):
            continue

        # 1. ជំងឺចម្បង (Best Match)
        primary = _enrich_disease_item(
            ai_name=r.get("name", ""),
            prob=float(r.get("conf", 0.0)),
            sym_list=r.get("sym", []),
            all_diseases=all_diseases,
            monitoring_id=monitoring_id,
            save_history=True,
        )
        r.update(primary)

        # 2. ជំងឺដែលអាចស្រដៀង (Similar Diseases >= 5%)
        similar_cards = []
        for s in r.get("similar", []):
            s_prob = float(s.get("prob", 0.0))
            if s_prob < 0.05:
                continue
            sim_item = _enrich_disease_item(
                ai_name=s.get("name", ""),
                prob=s_prob,
                sym_list=s.get("sym", []),
                all_diseases=all_diseases,
                monitoring_id=monitoring_id,
                save_history=True,
            )
            sim_item["note"] = s.get("note") or ""
            sim_item["is_similar"] = True
            similar_cards.append(sim_item)

        r["similar_cards"] = similar_cards

    return jsonify(results=results), 200


@scan_bp.route("/explain/<int:diagnosis_id>")
@login_required
def scan_explain(diagnosis_id):
    diagnosis = DiagnosisHistoryTable.query.filter_by(
        id=diagnosis_id,
        user_id=current_user.id,
    ).first()
    if not diagnosis:
        flash("រកមិនឃើញប្រវត្តិវិនិច្ឆ័យនេះទេ។", "warning")
        return redirect(url_for("user.diagnosis_input"))

    disease = DiseaseTable.query.get_or_404(diagnosis.disease_id)
    certainty = float(diagnosis.confidence or 0.0)
    certainty_percent = round(certainty * 100, 2)

    treatments = DiagnosisService.treatment_disease(
        disease_id=diagnosis.disease_id,
        certainty=certainty,
    )
    preventions = DiagnosisService.prevention_disease(
        disease_id=diagnosis.disease_id,
        include_general=True,
    )
    selected_symptoms = session.get("scan_ai_syms", {}).get(str(diagnosis_id), [])

    return render_template(
        "user_page/explain.html",
        disease=disease,
        diagnosis=diagnosis,
        logs=[],
        treatments=treatments,
        preventions=preventions,
        selected_symptoms=selected_symptoms,
        certainty=certainty,
        certainty_percent=certainty_percent,
        user=current_user,
    )