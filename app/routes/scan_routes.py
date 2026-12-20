"""
Scan blueprint: AI photo scan -> ជំងឺក្នុង DB -> history / ការព្យាបាល / ការបង្ការ
ជំនួស file route ចាស់ដែលមាន scan_bp
"""
import unicodedata

from flask import (Blueprint, render_template, request, jsonify, session,
                   url_for, redirect, flash, current_app)
from flask_login import login_required, current_user
from extensions import db, csrf
from app.models.diseases import DiseaseTable
from app.models.diagnosis_history import DiagnosisHistoryTable
from app.services.diagnosis_service import DiagnosisService
from app.services.scan_ai import knowledge as kb
from app.services.scan_ai.scan_service import start_loader, get_status, diagnose_images

scan_bp = Blueprint("scan", __name__, url_prefix="/scan")

# ======================================================================
# ការកំណត់ (ត្រូវសម្រេចជាមួយអ្នកជំនាញកសិកម្ម មុនប្រើជាមួយកសិករពិត)
# ======================================================================
# ពេល AI "មិនច្បាស់" (conf < MIN_CONFIDENCE ក្នុង service):
SAVE_HISTORY_WHEN_UNCERTAIN = False      # មិនរក្សា history សម្រាប់ការទាយខ្សោយ
ALLOW_TREATMENT_WHEN_UNCERTAIN = False   # មិនណែនាំការព្យាបាលជាក់លាក់

# softmax របស់ម៉ូដែល មិនមែនជា certainty factor របស់ MYCIN ទេ។
# កំណត់ដំបូងមិនឱ្យ AI តែឯងលើសកម្រិតនេះ ពេលជ្រើសការព្យាបាល
# (1.0 = ប្រើតម្លៃពីម៉ូដែលដោយផ្ទាល់ ដូច route ចាស់)
AI_CERTAINTY_CAP = 0.60

SIMILAR_MIN_PROB = 0.05                  # ជំងឺស្រដៀង: យកតែ >= 5%

# False = ត្រូវផ្ញើ CSRF token (header X-CSRFToken) ក្នុង fetch របស់ template
# True  = បណ្តោះអាសន្ន បើមិនទាន់កែ template
API_CSRF_EXEMPT = False

HEALTHY_MESSAGE = "មិនឃើញសញ្ញាជំងឺ។ ប្រសិនបើមានអំពើសង្ស័យ សូមពិគ្រោះអ្នកជំនាញកសិកម្ម។"

# ======================================================================
# ផ្គូផ្គង key (ពី service/knowledge) -> ជំងឺក្នុង DB
#   any = ពាក្យមួយណាក៏បាន   not = ពាក្យដែលត្រូវបដិសេធ
# ទំនើបជាងនេះ៖ បន្ថែមជួរ model_class_name ក្នុង tbl_diseases (ផ្គូផ្គងត្រង់)
# ======================================================================
DB_MATCH = {
    "blast":        {"any": ["ប្លាស", "ប្លាស់", "blast", "blas"], "not": []},
    "brownspot":    {"any": ["អុចត្នោត", "brown spot", "brownspot"], "not": ["narrow", "ចង្អៀត"]},
    "blb":          {"any": ["បាក់តេរី", "bacterial", "blb"], "not": []},
    "bakanae":      {"any": ["ខ្ពស់ដើម", "ឈ្មោល", "bakanae"], "not": []},
    "sheathrot":    {"any": ["រលួយស្រទាប់", "sheath rot"], "not": []},
    "sheathblight": {"any": ["រលាកស្រទាប់", "sheath blight"], "not": []},
    "falsesmut":    {"any": ["ក្លែងក្លាយ", "ដុំលឿង", "ធ្យូង", "គ្រាប់លឿង", "false smut", "smut"], "not": []},
    "alternaria":   {"any": ["អាល់ទែណា", "alternaria"], "not": []},
}

# ការណែនាំបម្រុង (ត្រូវឱ្យអ្នកជំនាញកសិកម្មផ្ទៀងផ្ទាត់ ហើយគួរផ្លាស់ទៅទុកក្នុង DB)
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


# ----------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------
def _nfc(s) -> str:
    return unicodedata.normalize("NFC", str(s or ""))


def _disease_text(d) -> str:
    return _nfc(f"{getattr(d, 'name_kh', '') or ''} {getattr(d, 'name_eng', '') or ''}").lower()


def _effective_certainty(prob) -> float:
    """តម្លៃដែលបញ្ជូនទៅ DiagnosisService (មិនឱ្យ softmax តែឯងគ្រប់គ្រងការព្យាបាល)។"""
    return min(float(prob), AI_CERTAINTY_CAP)


def _match_disease_in_db(key, raw_label, all_diseases):
    # 1) ផ្គូផ្គងត្រង់តាមឈ្មោះ class (បើមានជួរ model_class_name ក្នុង DB)
    raw = _nfc(raw_label)
    if raw:
        for d in all_diseases:
            mc = getattr(d, "model_class_name", None)
            if mc and _nfc(mc) == raw:
                return d
    # 2) ផ្គូផ្គងតាម key ពី knowledge (មិនទាយពេល key មិនស្គាល់)
    rule = DB_MATCH.get(key or "")
    if not rule:
        return None
    for d in all_diseases:
        text = _disease_text(d)
        if any(_nfc(k).lower() in text for k in rule["any"]) and \
                not any(_nfc(k).lower() in text for k in rule["not"]):
            return d
    return None


def _key_for_disease(disease):
    text = _disease_text(disease)
    for key, rule in DB_MATCH.items():
        if any(_nfc(k).lower() in text for k in rule["any"]) and \
                not any(_nfc(k).lower() in text for k in rule["not"]):
            return key
    return None


def _knowledge_symptoms(disease):
    key = _key_for_disease(disease)
    item = kb.KNOW.get(key) if key else None
    return list(item.get("sym", [])) if item else []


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


def _enrich_disease_item(*, name, key, raw_label, prob, sym_list, uncertain,
                         all_diseases, monitoring_id, primary):
    """
    primary=True  : ជំងឺចម្បង -> រក្សា history + ទាញការព្យាបាល
    primary=False : ជំងឺស្រដៀង -> ព័ត៌មាន + តំណតែប៉ុណ្ណោះ (គ្មាន history, គ្មានការព្យាបាល)
    """
    care = FALLBACK_CARE["default"] if uncertain else FALLBACK_CARE.get(key, FALLBACK_CARE["default"])
    payload = {
        "name": name,
        "key": key,
        "conf": float(prob),
        "sym": sym_list or [],
        "fallback_treatment": care["treatment"],
        "fallback_prevention": care["prevention"],
        "needs_confirmation": bool(uncertain),
        "confirm_url": url_for("user.diagnosis_input"),   # ទំព័រ Rule Base
    }

    disease = _match_disease_in_db(key, raw_label, all_diseases)
    if not disease:
        return payload

    payload.update({
        "disease_id": disease.id,
        "name_kh": getattr(disease, "name_kh", "") or name,
        "name_eng": getattr(disease, "name_eng", "") or "",
        "severity_level": getattr(disease, "severity_level", "") or "",
        "explanation": getattr(disease, "description", "") or getattr(disease, "explanation", "") or "",
        "db_image": _disease_image_url(disease),
        "treatment_url": url_for("user.disease_treatment", disease_id=disease.id),
        "prevention_url": url_for("user.disease_prevention", disease_id=disease.id),
    })
    if not primary:
        return payload

    # ---- history (តែជំងឺចម្បង ហើយមិនមែនការទាយខ្សោយ)
    diagnosis_id = None
    if SAVE_HISTORY_WHEN_UNCERTAIN or not uncertain:
        try:
            history = DiagnosisHistoryTable(
                user_id=current_user.id,
                user_name=current_user.username,
                disease_id=disease.id,
                confidence=float(prob),          # រក្សាតម្លៃពិតពី AI
                monitoring_id=monitoring_id,
                selected_symptoms="AI Photo Scan",
                status="Completed",
            )
            db.session.add(history)
            db.session.commit()
            diagnosis_id = history.id
        except Exception:
            db.session.rollback()
            current_app.logger.exception("[ScanAI] history save failed")

    # ---- ការព្យាបាល (ជាមួយ certainty ដែលកំណត់ក្រុមហ៊ុន)
    rec_data, rec_treat = None, None
    if (not uncertain) or ALLOW_TREATMENT_WHEN_UNCERTAIN:
        try:
            rec = DiagnosisService.get_treatment_recommendation(
                disease_id=disease.id,
                certainty=_effective_certainty(prob),
            )
            if isinstance(rec, dict):
                rec_data = {"message": rec.get("message", ""), "warning": rec.get("warning", "")}
                rec_treat = _serialize_treatment(rec.get("treatment"))
        except Exception:
            current_app.logger.exception("[ScanAI] recommendation failed")

    payload.update({
        "diagnosis_id": diagnosis_id,
        "recommendation": rec_data,
        "recommended_treatment": rec_treat,
        "explain_url": url_for("scan.scan_explain", diagnosis_id=diagnosis_id) if diagnosis_id else None,
    })
    return payload


# ----------------------------------------------------------------------
# routes
# ----------------------------------------------------------------------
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
def api_diagnose():
    mode = request.form.get("mode", "balanced")       # service ផ្ទៀងផ្ទាត់ម្តងទៀត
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
        uncertain = bool(r.get("uncertain"))

        # 1) ជំងឺចម្បង
        if r.get("is_healthy"):
            r.update({
                "message": HEALTHY_MESSAGE,
                "confirm_url": url_for("user.diagnosis_input"),
                "needs_confirmation": uncertain,
            })
        else:
            r.update(_enrich_disease_item(
                name=r.get("name", ""),
                key=r.get("key"),
                raw_label=r.get("raw_label"),
                prob=float(r.get("conf", 0.0)),
                sym_list=r.get("sym", []),
                uncertain=uncertain,
                all_diseases=all_diseases,
                monitoring_id=monitoring_id,
                primary=True,
            ))

        # 2) ជំងឺស្រដៀង (មិនរក្សា history មិនទាញការព្យាបាល)
        similar_cards = []
        for s in r.get("similar", []):
            s_prob = float(s.get("prob", 0.0))
            if s_prob < SIMILAR_MIN_PROB:
                continue
            item = _enrich_disease_item(
                name=s.get("name", ""),
                key=s.get("key"),
                raw_label=None,
                prob=s_prob,
                sym_list=s.get("sym", []),
                uncertain=uncertain,
                all_diseases=all_diseases,
                monitoring_id=monitoring_id,
                primary=False,
            )
            item["note"] = s.get("note") or ""
            item["is_similar"] = True
            similar_cards.append(item)
        r["similar_cards"] = similar_cards

    return jsonify(results=results), 200


if API_CSRF_EXEMPT:
    csrf.exempt(api_diagnose)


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
    certainty = float(diagnosis.confidence or 0.0)          # តម្លៃពិតពី AI (បង្ហាញ)
    certainty_percent = round(certainty * 100, 2)
    effective = _effective_certainty(certainty)             # ប្រើជ្រើសការព្យាបាល

    treatments = DiagnosisService.treatment_disease(
        disease_id=diagnosis.disease_id,
        certainty=effective,
    )
    preventions = DiagnosisService.prevention_disease(
        disease_id=diagnosis.disease_id,
        include_general=True,
    )
    # រោគសញ្ញាមកពី knowledge តាមជំងឺ (មិនពឹង session cookie ទៀត)
    selected_symptoms = _knowledge_symptoms(disease)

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
        is_ai_scan=True,
    )