
"""
Scan Route
AI Rice Disease Detection + MYCIN Expert System
Features:
1. AI image prediction
2. Match AI prediction with tbl_diseases
3. MYCIN Certainty Factor inference
4. Save diagnosis history
5. Treatment and prevention recommendations
6. Explain diagnosis
7. Exception handling and logging
"""
import re
import logging
from datetime import datetime
from difflib import SequenceMatcher
from types import SimpleNamespace
from flask import (
    Blueprint,
    render_template,
    request,
    jsonify,
    session,
    url_for,
    redirect,
    flash,
)
from flask_login import login_required, current_user
from werkzeug.exceptions import HTTPException
from extensions import db, csrf
from app.models.diseases import DiseaseTable
from app.models.diagnosis_history import DiagnosisHistoryTable
from app.models.rules import RulesTable
from app.models.rule_conditions import RuleConditionsTable
from app.models.symptoms import SymptomsTable
from app.services.diagnosis_service import DiagnosisService
from app.services.scan_ai.scan_service import (
    start_loader,
    get_status,
    diagnose_images,
)
# TODO: Change this import to the actual decorator module in your project.
from app.decorators.access import role_required, permission_required

# ============================================================
# CONFIGURATION
# ============================================================
scan_bp = Blueprint("scan", __name__, url_prefix="/scan")
logger = logging.getLogger(__name__)
MAX_SCAN_CONF = 0.90

# ============================================================
# HELPER 1: NORMALIZE TEXT
# ============================================================
def _normalize_text(text: str) -> str:
    try:
        return re.sub(
            r"\s+",
            " ",
            (text or "").strip().lower()
        )

    except Exception:
        logger.exception("[Normalize Text Error]")
        return ""

# ============================================================
# HELPER 2: MATCH AI DISEASE WITH DATABASE
# ============================================================
def _match_disease_in_db(ai_name: str, all_diseases: list):
    """
    Match AI class name with:
    - disease.name_kh
    - disease.name_eng
    Return matched DiseaseTable object or None.
    """

    try:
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

        for disease in all_diseases:

            db_candidates = [
                _normalize_text(getattr(disease, "name_kh", "")),
                _normalize_text(getattr(disease, "name_eng", "")),
            ]

            db_candidates = [
                candidate
                for candidate in db_candidates
                if candidate
            ]

            score = 0.0

            for db_name in db_candidates:

                if db_name == full_ai or db_name in parts:
                    score = max(score, 1.0)

                elif (
                    db_name in full_ai
                    or any(
                        p in db_name or db_name in p
                        for p in parts
                        if len(p) >= 3
                    )
                ):
                    score = max(score, 0.90)

                else:
                    for part in parts:
                        ratio = SequenceMatcher(
                            None,
                            part,
                            db_name
                        ).ratio()

                        if ratio > score:
                            score = ratio

            if score > best_score:
                best_score = score
                best_disease = disease

        return best_disease if best_score >= 0.72 else None

    except Exception:
        logger.exception("[Match Disease Error]")
        return None


# ============================================================
# HELPER 3: GET DISEASE SYMPTOMS FROM DATABASE
# ============================================================

def _get_disease_symptom_ids_from_db(disease_id: int) -> list:
    """
    Get symptom IDs from:
    tbl_rules
    tbl_rule_conditions
    """
    try:
        query = RulesTable.query.filter_by(disease_id=disease_id)
        if hasattr(RulesTable, "is_active"):
            query = query.filter_by(is_active=True)

        rules = query.order_by(RulesTable.id.asc()).all()

        if not rules:
            return []

        rule_ids = [
            rule.id
            for rule in rules
        ]

        conditions = (
            RuleConditionsTable.query
            .filter(
                RuleConditionsTable.rule_id.in_(rule_ids)
            )
            .order_by(
                RuleConditionsTable.id.asc()
            )
            .all()
        )

        seen = set()
        symptom_ids = []

        for condition in conditions:
            symptom_id = getattr(
                condition,
                "symptom_id",
                None
            )
            if symptom_id:
                symptom_id = int(symptom_id)
                if symptom_id not in seen:
                    seen.add(symptom_id)
                    symptom_ids.append(symptom_id)

        return symptom_ids
    except Exception:
        db.session.rollback()
        logger.exception("[Get Disease Symptoms Error]")
        return []


# ============================================================
# HELPER 4: INFER MATCHING SYMPTOMS
# ============================================================
def _infer_matching_symptoms(disease_id: int, ai_conf: float):
    """
    Find a symptom subset whose MYCIN CF is closest
    to the AI prediction confidence.

    AI confidence and MYCIN CF are different measures.
    This function retains the original matching approach.
    """

    try:
        target_cf = min(max(float(ai_conf), 0.0),MAX_SCAN_CONF)
        all_sids = _get_disease_symptom_ids_from_db(disease_id)
        if not all_sids:
            return [], target_cf

        best_sids = None
        best_cf = None
        best_diff = float("inf")
        for k in range(1, len(all_sids) + 1):
            subset = all_sids[:k]
            try:
                conclusions, _, _ = DiagnosisService.infer(subset)

            except Exception:
                logger.exception(
                    "[Scan AI MYCIN Infer Error]"
                )
                continue

            if disease_id in conclusions:
                inferred_cf = min(
                    float(
                        conclusions[disease_id].get(
                            "certainty",
                            0.0
                        )
                    ),
                    MAX_SCAN_CONF
                )
                diff = abs(
                    inferred_cf - target_cf
                )
                if diff < best_diff:
                    best_diff = diff
                    best_sids = subset
                    best_cf = inferred_cf

        # Fallback when no MYCIN conclusion is found.
        if not best_sids:

            count = max(
                1,
                min(
                    len(all_sids),
                    round(len(all_sids) * target_cf)
                )
            )

            best_sids = all_sids[:count]
            best_cf = target_cf

        return (
            best_sids,
            min(float(best_cf), MAX_SCAN_CONF)
        )

    except Exception:
        logger.exception("[Infer Matching Symptoms Error]")
        return [], min(
            max(float(ai_conf or 0.0), 0.0),
            MAX_SCAN_CONF
        )
# ============================================================
# HELPER 5: FORMAT SYMPTOM NAMES
# ============================================================
def _format_symptom_names(symptom_ids: list) -> list:

    try:
        if not symptom_ids:
            return []
        rows = (
            SymptomsTable.query
            .filter(
                SymptomsTable.id.in_(symptom_ids)
            )
            .all()
        )
        symptom_map = {
            symptom.id: (
                f"{symptom.name_kh} ({symptom.name_eng})"
                if symptom.name_eng
                else symptom.name_kh
            )
            for symptom in rows
        }
        return [
            symptom_map[sid]
            for sid in symptom_ids
            if sid in symptom_map
        ]

    except Exception:
        db.session.rollback()
        logger.exception("[Format Symptoms Error]")
        return []


# ============================================================
# HELPER 6: SERIALIZE TREATMENT
# ============================================================
def _serialize_treatment(treatment):
    try:
        if not treatment:
            return None
        def treatment_image_url(image):
            if not image:
                return None
            if image.startswith(("http://", "https://")):
                return image
            return url_for(
                "static",
                filename=f"images/treatments/{image}"
            )
        if isinstance(treatment, dict):
            return {
                "method": treatment.get("method", ""),
                "image": treatment_image_url(treatment.get("image")),
                "min_cf": float(treatment.get("min_cf") or 0),
                "active_ingredient": treatment.get("active_ingredient","N/A"),
                "phi_days": treatment.get("phi_days","N/A"),
                "safety_precautions": treatment.get("safety_precautions",""),
            }

        return {
            "method": getattr(
                treatment,
                "method",
                ""
            ) or "",

            "image": treatment_image_url(getattr(treatment, "image", None)),
            "min_cf": float(getattr(treatment, "min_cf", 0) or 0),
            "active_ingredient": getattr(
                treatment,
                "active_ingredient",
                "N/A"
            ) or "N/A",

            "phi_days": getattr(
                treatment,
                "phi_days",
                "N/A"
            ) or "N/A",

            "safety_precautions": getattr(
                treatment,
                "safety_precautions",
                ""
            ) or "",
        }
    except Exception:
        logger.exception("[Serialize Treatment Error]")
        return None


# ============================================================
# HELPER 7: DISEASE IMAGE URL
# ============================================================
def _disease_image_url(disease):
    try:
        image = getattr(
            disease,
            "image",
            None
        )
        if not image:
            return None

        if image.startswith(
            ("http://", "https://")
        ):
            return image
        return url_for(
            "static",
            filename=f"images/diseases/{image}"
        )

    except Exception:
        logger.exception("[Disease Image URL Error]")
        return None


# ============================================================
# HELPER 8: SAVE DIAGNOSIS HISTORY
# ============================================================

def _save_history_safe(
    disease_id: int,
    certainty: float,
    symptom_ids: list,
    monitoring_id
):
    """
    Save diagnosis history.

    If saving with monitoring_id fails,
    retry without monitoring_id.
    """

    selected_str = ",".join(
        str(sid)
        for sid in symptom_ids
    )

    monitoring_options = (
        (monitoring_id, None)
        if monitoring_id is not None
        else (None,)
    )

    for mon_id in monitoring_options:

        try:
            history = DiagnosisHistoryTable(
                user_id=current_user.id,
                user_name=current_user.username,
                disease_id=disease_id,
                confidence=round(
                    float(certainty),
                    4
                ),
                monitoring_id=mon_id,
                selected_symptoms=selected_str,
                status="Completed",
            )

            db.session.add(history)
            db.session.commit()

            return history.id

        except Exception:
            db.session.rollback()

            logger.exception(
                "[Scan History Save Error: monitoring_id=%s]",
                mon_id
            )

    return None


# ============================================================
# HELPER 9: ENRICH AI DISEASE RESULT
# ============================================================

def _enrich_disease_item(
    ai_name: str,
    ai_prob: float,
    all_diseases: list,
    monitoring_id,
    save_history: bool = True
):
    """
    Combine:
    AI prediction
    Database disease
    MYCIN inference
    Diagnosis history
    Treatment recommendation
    """

    try:
        capped_ai_prob = min(
            max(float(ai_prob), 0.0),
            MAX_SCAN_CONF
        )

        payload = {
            "name": ai_name,
            "conf": capped_ai_prob,
            "matched_symptoms": [],
            "symptom_ids": [],
        }

        # 1. Match AI prediction with database.
        disease = _match_disease_in_db(
            ai_name,
            all_diseases
        )

        if not disease:
            return payload

        # 2. Find matching symptom IDs and MYCIN CF.
        symptom_ids, final_cf = _infer_matching_symptoms(
            disease.id,
            capped_ai_prob
        )

        symptom_names = _format_symptom_names(
            symptom_ids
        )

        # 3. Save primary diagnosis history.
        diagnosis_id = None

        if save_history:

            diagnosis_id = _save_history_safe(
                disease.id,
                final_cf,
                symptom_ids,
                monitoring_id
            )

        # 4. Get treatment recommendation.
        recommendation_data = None
        recommended_treatment = None

        try:
            recommendation = (
                DiagnosisService.get_treatment_recommendation(
                    disease_id=disease.id,
                    certainty=final_cf
                )
            )

            if isinstance(recommendation, dict):

                recommendation_data = {
                    "message": recommendation.get(
                        "message",
                        ""
                    ),
                    "warning": recommendation.get(
                        "warning",
                        ""
                    ),
                }

                treatments = recommendation.get("treatments") or []
                recommended_treatment = _serialize_treatment(
                    treatments[0] if treatments else None
                )

        except Exception:
            logger.exception(
                "[Scan Treatment Recommendation Error]"
            )

        # 5. Build explanation URL.
        if diagnosis_id:

            explain_url = url_for(
                "scan.scan_explain",
                diagnosis_id=diagnosis_id
            )

        else:

            explain_url = url_for(
                "scan.scan_explain_by_disease",
                disease_id=disease.id,
                conf=round(final_cf, 4),
                sids=",".join(
                    str(x)
                    for x in symptom_ids
                )
            )

        # 6. Build final response.
        payload.update({

            "disease_id": disease.id,

            "diagnosis_id": diagnosis_id,

            "conf": final_cf,

            "ai_conf": capped_ai_prob,

            "name_kh": getattr(
                disease,
                "name_kh",
                ""
            ) or ai_name,

            "name_eng": getattr(
                disease,
                "name_eng",
                ""
            ) or "",

            "severity_level": getattr(
                disease,
                "severity_level",
                ""
            ) or "",

            "explanation": (
                getattr(disease, "description", "")
                or getattr(disease, "explanation", "")
                or ""
            ),

            "db_image": _disease_image_url(disease),

            "symptom_ids": symptom_ids,

            "matched_symptoms": symptom_names,

            "recommendation": recommendation_data,

            "recommended_treatment": recommended_treatment,

            "explain_url": explain_url,

            "treatment_url": url_for(
                "user.disease_treatment",
                disease_id=disease.id
            ),

            "prevention_url": url_for(
                "user.disease_prevention",
                disease_id=disease.id
            ),
        })

        return payload

    except Exception:
        logger.exception("[Enrich Disease Item Error]")

        return {
            "name": ai_name,
            "conf": min(
                max(float(ai_prob or 0.0), 0.0),
                MAX_SCAN_CONF
            ),
            "matched_symptoms": [],
            "symptom_ids": [],
            "error": "Unable to load disease details."
        }


# ============================================================
# ROUTE 1: SCAN PAGE
# ===========================================================
# @scan_bp.route("/")
# @login_required
# @role_required("Admin", "User", "Expert")
# @permission_required("SCAN_AI")
# def scan_page():
#     try:
#         start_loader()
#         return render_template("diagnosis_page/scan_ai.html")

#     except HTTPException:
#         raise
#     except Exception:
#         logger.exception("[Scan Page Error]")
#         flash("មានបញ្ហាក្នុងការបើកទំព័រ AI Diagnosis។","danger")
#         return redirect(url_for("user.diagnosis_input"))
# ============================================================
# ROUTE 2: AI MODEL STATUS
# ============================================================
@scan_bp.route("/api/status",methods=["GET"])
@login_required
@role_required("Admin", "User", "Expert")
@permission_required("SCAN_AI")
def api_status():
    try:
        start_loader()
        status = get_status()
        return jsonify({
            "success": True,
            "data": status,
            **status
        }), 200

    except Exception:
        logger.exception("[Scan API Status Error]")

        return jsonify({
            "success": False,
            "error": "Unable to get AI model status."
        }), 500


# ============================================================
# ROUTE 3: AI IMAGE DIAGNOSIS
# ============================================================

@scan_bp.route("/api/diagnose",methods=["POST"])
@login_required
@role_required("Admin", "User", "Expert")
@permission_required("SCAN_AI")
@csrf.exempt
def api_diagnose():

    try:

        # ----------------------------------------
        # STEP 1: GET REQUEST DATA
        # ----------------------------------------

        mode = request.form.get(
            "mode",
            "balanced"
        )

        files = request.files.getlist(
            "images"
        )

        if not files:

            return jsonify({
                "success": False,
                "error": "សូមជ្រើសរើសរូបភាពយ៉ាងតិច ១ សន្លឹក។"
            }), 400

        # ----------------------------------------
        # STEP 2: AI IMAGE PREDICTION
        # ----------------------------------------

        try:

            results, error, status_code = diagnose_images(
                files,
                mode=mode
            )

            if error:

                return jsonify({
                    "success": False,
                    "error": error
                }), status_code

        except Exception:

            logger.exception(
                "[AI Image Prediction Error]"
            )

            return jsonify({
                "success": False,
                "error": "មានបញ្ហាក្នុងការដំណើរការ AI Model។"
            }), 500

        # ----------------------------------------
        # STEP 3: GET ACTIVE DISEASES
        # ----------------------------------------

        try:

            all_diseases = (
                DiseaseTable.query
                .filter_by(is_active=True)
                .all()
            )

            monitoring_id = session.get(
                "monitoring_id"
            )

        except Exception:

            db.session.rollback()

            logger.exception(
                "[Disease Database Query Error]"
            )

            return jsonify({
                "success": False,
                "error": "មិនអាចទាញយកទិន្នន័យជំងឺពី Database បានទេ។"
            }), 500

        # ----------------------------------------
        # STEP 4: PROCESS AI RESULTS
        # ----------------------------------------

        for result in results:

            if not result.get("ok"):
                continue

            # Primary disease
            if not result.get("is_healthy"):

                primary = _enrich_disease_item(
                    ai_name=result.get("name", ""),
                    ai_prob=float(
                        result.get("conf", 0.0)
                    ),
                    all_diseases=all_diseases,
                    monitoring_id=monitoring_id,
                    save_history=True
                )

                result.update(primary)

            # Similar disease predictions
            similar_cards = []

            for similar in result.get("similar", []):

                similar_prob = min(
                    max(
                        float(similar.get("prob", 0.0)),
                        0.0
                    ),
                    MAX_SCAN_CONF
                )

                if similar_prob < 0.05:
                    continue

                similar_item = _enrich_disease_item(
                    ai_name=similar.get("name", ""),
                    ai_prob=similar_prob,
                    all_diseases=all_diseases,
                    monitoring_id=monitoring_id,

                    # Do not save history for similar predictions.
                    save_history=False
                )

                if similar_item.get("disease_id"):

                    similar_item["is_similar"] = True

                    similar_cards.append(
                        similar_item
                    )

            result["similar_cards"] = similar_cards

        # ----------------------------------------
        # STEP 5: RETURN RESULTS
        # ----------------------------------------

        return jsonify({
            "success": True,
            "results": results
        }), 200

    except HTTPException:
        raise

    except Exception:

        db.session.rollback()

        logger.exception(
            "[Scan AI Diagnosis Route Error]"
        )

        return jsonify({
            "success": False,
            "error": "មានបញ្ហាក្នុងការធ្វើរោគវិនិច្ឆ័យ។ សូមព្យាយាមម្ដងទៀត។"
        }), 500


# ============================================================
# ROUTE 4: EXPLAIN DIAGNOSIS HISTORY
# ============================================================

@scan_bp.route("/explain/<int:diagnosis_id>")
@login_required
@role_required("Admin", "User", "Expert")
@permission_required("SCAN_AI")
def scan_explain(diagnosis_id):

    try:

        # ----------------------------------------
        # STEP 1: GET DIAGNOSIS HISTORY
        # ----------------------------------------

        diagnosis = DiagnosisHistoryTable.query.filter_by(
            id=diagnosis_id,
            user_id=current_user.id
        ).first()

        if not diagnosis:

            flash(
                "រកមិនឃើញប្រវត្តិវិនិច្ឆ័យនេះទេ។",
                "warning"
            )

            return redirect(
                url_for("user.dashboard")
            )

        # ----------------------------------------
        # STEP 2: GET DISEASE
        # ----------------------------------------

        disease = DiseaseTable.query.get_or_404(
            diagnosis.disease_id
        )

        certainty = min(
            max(
                float(diagnosis.confidence or 0.0),
                0.0
            ),
            MAX_SCAN_CONF
        )

        # ----------------------------------------
        # STEP 3: GET SELECTED SYMPTOMS
        # ----------------------------------------

        symptom_ids = [
            int(x.strip())
            for x in (
                diagnosis.selected_symptoms or ""
            ).split(",")
            if x.strip().isdigit()
        ]

        if not symptom_ids:

            symptom_ids, _ = _infer_matching_symptoms(
                disease.id,
                certainty
            )

        selected_symptoms = _format_symptom_names(
            symptom_ids
        )

        # ----------------------------------------
        # STEP 4: MYCIN RULE INFERENCE
        # ----------------------------------------

        logs = []

        if symptom_ids:

            try:

                _, rule_trace, _ = DiagnosisService.infer(
                    symptom_ids
                )

                logs = DiagnosisService.explain_disease(
                    disease.id,
                    rule_trace
                ) or []

                session["selected_symptoms"] = symptom_ids

                session["rule_trace"] = rule_trace

            except Exception:

                logger.exception(
                    "[Scan Explain MYCIN Error]"
                )

        # ----------------------------------------
        # STEP 5: CALCULATE FINAL CF
        # ----------------------------------------

        overall_cf = (
            min(
                max(float(logs[-1]["cf_after"]), 0.0),
                MAX_SCAN_CONF
            )
            if logs
            else certainty
        )

        certainty_percent = round(
            overall_cf * 100,
            2
        )

        # ----------------------------------------
        # STEP 6: TREATMENT AND PREVENTION
        # ----------------------------------------

        treatments = DiagnosisService.treatment_disease(
            disease_id=disease.id,
            certainty=overall_cf
        )

        preventions = DiagnosisService.prevention_disease(
            disease_id=disease.id,
            include_general=True
        )

        # ----------------------------------------
        # STEP 7: RENDER PAGE
        # ----------------------------------------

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
            user=current_user
        )

    except HTTPException:
        raise

    except Exception:

        logger.exception(
            "[Scan Explain Route Error]"
        )

        flash(
            "មានបញ្ហាក្នុងការបង្ហាញលទ្ធផល Diagnosis។",
            "danger"
        )

        return redirect(
            url_for("user.dashboard")
        )


# ============================================================
# ROUTE 5: EXPLAIN DISEASE WITHOUT SAVED HISTORY
# ============================================================

@scan_bp.route("/explain/disease/<int:disease_id>")
@login_required
@role_required("Admin", "User", "Expert")
@permission_required("SCAN_AI")
def scan_explain_by_disease(disease_id):

    try:

        # ----------------------------------------
        # STEP 1: GET DISEASE
        # ----------------------------------------

        disease = DiseaseTable.query.get_or_404(
            disease_id
        )

        # ----------------------------------------
        # STEP 2: GET CONFIDENCE AND SYMPTOMS
        # ----------------------------------------

        certainty = min(
            max(
                request.args.get(
                    "conf",
                    default=0.0,
                    type=float
                ),
                0.0
            ),
            MAX_SCAN_CONF
        )

        sids_raw = request.args.get(
            "sids",
            ""
        )

        symptom_ids = [
            int(x.strip())
            for x in sids_raw.split(",")
            if x.strip().isdigit()
        ]

        if not symptom_ids:

            symptom_ids, _ = _infer_matching_symptoms(
                disease.id,
                certainty
            )

        selected_symptoms = _format_symptom_names(
            symptom_ids
        )

        # ----------------------------------------
        # STEP 3: MYCIN INFERENCE
        # ----------------------------------------

        logs = []

        if symptom_ids:

            try:

                _, rule_trace, _ = DiagnosisService.infer(
                    symptom_ids
                )

                logs = DiagnosisService.explain_disease(
                    disease.id,
                    rule_trace
                ) or []

                session["selected_symptoms"] = symptom_ids

                session["rule_trace"] = rule_trace

            except Exception:

                logger.exception(
                    "[Scan Explain Fallback Inference Error]"
                )

        # ----------------------------------------
        # STEP 4: CALCULATE CERTAINTY
        # ----------------------------------------

        overall_cf = (
            min(
                max(float(logs[-1]["cf_after"]), 0.0),
                MAX_SCAN_CONF
            )
            if logs
            else certainty
        )

        certainty_percent = round(
            overall_cf * 100,
            2
        )

        # ----------------------------------------
        # STEP 5: CREATE TEMPORARY DIAGNOSIS
        # ----------------------------------------

        diagnosis = SimpleNamespace(
            id=0,
            disease_id=disease.id,
            confidence=overall_cf,
            created_at=datetime.now(),
            status="Completed"
        )

        # ----------------------------------------
        # STEP 6: TREATMENT AND PREVENTION
        # ----------------------------------------

        treatments = DiagnosisService.treatment_disease(
            disease_id=disease.id,
            certainty=overall_cf
        )

        preventions = DiagnosisService.prevention_disease(
            disease_id=disease.id,
            include_general=True
        )

        # ----------------------------------------
        # STEP 7: RENDER PAGE
        # ----------------------------------------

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
            user=current_user
        )

    except HTTPException:
        raise

    except Exception:

        logger.exception(
            "[Scan Explain By Disease Error]"
        )
        flash(
            "មានបញ្ហាក្នុងការបង្ហាញព័ត៌មានជំងឺ។",
            "danger"
        )
        return redirect(
            url_for("user.dashboard")
        )
