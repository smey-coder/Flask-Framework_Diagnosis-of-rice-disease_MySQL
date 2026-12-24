from typing import Dict, List, Set, Tuple

from charset_normalizer.api import logger
from app.models.rules import RulesTable
from app.models.diseases import DiseaseTable
from app.models.rule_conditions import RuleConditionsTable
from app.models.symptoms import SymptomsTable
from app.models.treatments import TreatmentTable
from app.models.preventions import PreventionTable
from app.services.audit_service import log_audit

CHEMICAL_TYPES = {"chemical", "chemical control", "គីមី"}
class DiagnosisService:
    """
    Expert system service using MYCIN certainty factor.
    Supports partial matches and explanation logs.
    """
    #Version 1
    # @staticmethod
    # def combine_cfs(cf1: float, cf2: float) -> float:
    #     """Combine two certainty factors using MYCIN formula."""
    #     return cf1 + cf2 * (1 - cf1)
    
    #Version 2
    @staticmethod
    def combine_cfs(cf1: float, cf2: float) -> float:
        """
        Combine two certainty factors using full MYCIN formula.
        Supports positive (supporting) and negative (weakening) evidence.
        """
        # ករណីទាំងពីរវិជ្ជមាន (Supporting evidence)
        if cf1 >= 0 and cf2 >= 0:
            return cf1 + cf2 * (1.0 - cf1)
        
        # ករណីទាំងពីរអវិជ្ជមាន (Conflicting / Weakening evidence)
        elif cf1 < 0 and cf2 < 0:
            return cf1 + cf2 * (1.0 + cf1)
        
        # ករណីមួយវិជ្ជមាន មួយអវិជ្ជមាន
        else:
            denominator = 1.0 - min(abs(cf1), abs(cf2))
            if denominator == 0:
                return 0.0
            return (cf1 + cf2) / denominator
    #Version 1
    # @classmethod
    # def infer(cls, selected_symptom_ids: List[int]) -> Tuple[Dict[int, dict], Dict[str, List[dict]], List[dict]]:
    #     """
    #     Infer diseases based on selected symptoms.
    #     Returns:
    #         conclusions: {disease_id: {"disease": DiseaseTable, "certainty": float}}
    #         rule_trace: applied rules per disease (keyed by str disease_id)
    #         skipped_rules: rules not satisfied
    #     """
    #     facts: Set[int] = set(selected_symptom_ids or [])
    #     conclusions: Dict[int, dict] = {}
    #     rule_trace: Dict[str, List[dict]] = {}
    #     skipped_rules: List[dict] = []

    #     # Prefetch all active rules, diseases, and symptoms
    #     rules = RulesTable.query.filter_by(is_active=True).all() or []
    #     diseases = {d.id: d for d in DiseaseTable.query.all()}
    #     symptoms = {s.id: s for s in SymptomsTable.query.all()}

    #     for rule in rules:
    #         disease = diseases.get(rule.disease_id)
    #         if not disease:
    #             continue

    #         conditions = RuleConditionsTable.query.filter_by(rule_id=rule.id, is_active=True).all() or []
    #         condition_ids = {c.symptom_id for c in conditions}
    #         if not condition_ids:
    #             continue

    #         matched_ids = condition_ids & facts
    #         unmatched_ids = condition_ids - facts
    #         matched_count = len(matched_ids)
    #         total_count = len(condition_ids)

    #         str_disease_id = str(disease.id)

    #         if matched_count > 0:
    #             # Get certainty directly from tbl_rule / RulesTable
    #             rule_cf = float(getattr(rule, "certainty", 0.0) or 0.0)
    #             adjusted_cf = rule_cf * (matched_count / total_count)

    #             # 1. Initialize disease entry in conclusions
    #             if disease.id not in conclusions:
    #                 conclusions[disease.id] = {"disease": disease, "certainty": 0.0}
                
    #             # 2. Guarantee rule_trace key exists for string ID
    #             if str_disease_id not in rule_trace:
    #                 rule_trace[str_disease_id] = []

    #             # 3. Read current certainty BEFORE applying this rule
    #             prev_cf = float(conclusions[disease.id]["certainty"])

    #             # 4. Combine previous CF with this rule's contribution
    #             new_cf = cls.combine_cfs(prev_cf, adjusted_cf)
    #             conclusions[disease.id]["certainty"] = new_cf

    #             matched_names = [symptoms[sid].symptom_name for sid in matched_ids if sid in symptoms]
    #             unmatched_names = [symptoms[sid].symptom_name for sid in unmatched_ids if sid in symptoms]
    #             # 5. Append step trace with accurate prev_cf
    #             rule_trace[str_disease_id].append({
    #                 "rule_id": rule.id,
    #                 "matched": matched_names,
    #                 "unmatched": unmatched_names,
    #                 "cf_before": float(round(prev_cf, 4)),       # CF prior to applying this rule
    #                 "rule_cf": float(round(adjusted_cf, 4)),     # Adjusted CF contribution from tbl_rule
    #                 "cf_after": float(round(new_cf, 4)),          # Combined CF after rule application
    #                 "explanation": getattr(rule, "explanation", "") or ""
    #             })
    #         else:
    #             # Track skipped rules
    #             missing_names = [symptoms[sid].symptom_name for sid in condition_ids if sid in symptoms]
    #             current_disease_cf = conclusions.get(disease.id, {}).get("certainty", 0.0)
                
    #             skipped_rules.append({
    #                 "rule_id": rule.id,
    #                 "disease": disease.disease_name,
    #                 "missing": missing_names,
    #                 "unmatched": unmatched_names,
    #                 "cf_before": float(round(current_disease_cf, 4)),
    #                 "rule_cf": 0.0,
    #                 "cf_after": float(round(current_disease_cf, 4)),
    #                 "explanation": "No symptoms matched for this rule."
    #             })

    #     # Sort conclusions by certainty descending
    #     sorted_conclusions = dict(
    #         sorted(conclusions.items(), key=lambda item: item[1]['certainty'], reverse=True)
    #     )

    #     # Audit Log execution
    #     try:
    #         diagnosis_results = [
    #             {
    #                 "disease_id": disease_id,
    #                 "disease_name": result["disease"].disease_name,
    #                 "certainty": round(result["certainty"] * 100, 2)
    #             }
    #             for disease_id, result in sorted_conclusions.items()
    #         ]
    #         log_audit(
    #             action="Diagnosis",
    #             table_name="diagnosis_history",
    #             record_id=0,
    #             before_data=None,
    #             after_data={
    #                 "description": "User diagnosed rice disease.",
    #                 "selected_symptoms": selected_symptom_ids,
    #                 "diagnosis_results": diagnosis_results
    #             }
    #         )
    #     except Exception as e:
    #         print(f"Audit Error: {e}")

    #     return sorted_conclusions, rule_trace, skipped_rules

    #Version 2
    # @classmethod
    # def infer(cls, selected_symptom_ids: List[int]) -> Tuple[Dict[int, dict], Dict[str, List[dict]], List[dict]]:
    #     """
    #     Infer diseases based on selected symptoms.
    #     Returns:
    #         conclusions: {disease_id: {"disease": DiseaseTable, "certainty": float}}
    #         rule_trace: applied rules per disease (keyed by str disease_id)
    #         skipped_rules: rules not satisfied
    #     """
    #     facts: Set[int] = set(selected_symptom_ids or [])
    #     conclusions: Dict[int, dict] = {}
    #     rule_trace: Dict[str, List[dict]] = {}
    #     skipped_rules: List[dict] = []

    #     # 1. Prefetch all active rules, diseases, and symptoms
    #     rules = RulesTable.query.filter_by(is_active=True).all() or []
    #     diseases = {d.id: d for d in DiseaseTable.query.all()}
    #     symptoms = {s.id: s for s in SymptomsTable.query.all()}

    #     # 2. Optimization: Prefetch ALL active rule conditions at once (Avoid N+1 queries in loop)
    #     all_conditions = RuleConditionsTable.query.filter_by(is_active=True).all() or []
    #     rule_conditions_map: Dict[int, List] = {}
    #     for cond in all_conditions:
    #         rule_conditions_map.setdefault(cond.rule_id, []).append(cond)

    #     for rule in rules:
    #         disease = diseases.get(rule.disease_id)
    #         if not disease:
    #             continue

    #         # Get prefetched conditions for this rule
    #         conditions = rule_conditions_map.get(rule.id, [])
    #         condition_ids = {c.symptom_id for c in conditions}
    #         if not condition_ids:
    #             continue

    #         matched_ids = condition_ids & facts
    #         unmatched_ids = condition_ids - facts
    #         matched_count = len(matched_ids)
    #         total_count = len(condition_ids)

    #         str_disease_id = str(disease.id)

    #         # Pre-resolve symptom names for both matched & unmatched
    #         matched_names = [
    #             f"{symptoms[sid].name_kh} ({symptoms[sid].name_eng})"
    #             if symptoms[sid].name_eng
    #             else symptoms[sid].name_kh
    #             for sid in matched_ids if sid in symptoms
    #         ]
    #         unmatched_names = [
    #             f"{symptoms[sid].name_kh} ({symptoms[sid].name_eng})"
    #             if symptoms[sid].name_eng
    #             else symptoms[sid].name_kh
    #             for sid in unmatched_ids if sid in symptoms
    #         ]

    #         if matched_count > 0:
    #             # Get certainty directly from tbl_rule / RulesTable
    #             rule_cf = float(getattr(rule, "certainty", 0.0) or 0.0)
    #             adjusted_cf = rule_cf * (matched_count / total_count)

    #             # Initialize disease entry in conclusions
    #             if disease.id not in conclusions:
    #                 conclusions[disease.id] = {"disease": disease, "certainty": 0.0}
                
    #             # Guarantee rule_trace key exists for string ID
    #             if str_disease_id not in rule_trace:
    #                 rule_trace[str_disease_id] = []

    #             # Read current certainty BEFORE applying this rule
    #             prev_cf = float(conclusions[disease.id]["certainty"])

    #             # Combine previous CF with this rule's contribution
    #             new_cf = cls.combine_cfs(prev_cf, adjusted_cf)
    #             conclusions[disease.id]["certainty"] = new_cf

    #             # Append step trace
    #             rule_trace[str_disease_id].append({
    #                 "rule_id": rule.id,
    #                 "matched": matched_names,
    #                 "unmatched": unmatched_names,
    #                 "cf_before": float(round(prev_cf, 4)),
    #                 "rule_cf": float(round(adjusted_cf, 4)),
    #                 "cf_after": float(round(new_cf, 4)),
    #                 "explanation": getattr(rule, "explanation", "") or ""
    #             })
    #         else:
    #             # Track skipped rules safely
    #             current_disease_cf = conclusions.get(disease.id, {}).get("certainty", 0.0)
                
    #             skipped_rules.append({
    #                 "rule_id": rule.id,
    #                 "disease": disease.name_kh + (f" ({disease.name_eng})" if disease.name_eng else ""),
    #                 "missing": unmatched_names,  # All required conditions were missed
    #                 "unmatched": unmatched_names,
    #                 "cf_before": float(round(current_disease_cf, 4)),
    #                 "rule_cf": 0.0,
    #                 "cf_after": float(round(current_disease_cf, 4)),
    #                 "explanation": "No symptoms matched for this rule."
    #             })

    #     # Sort conclusions by certainty descending
    #     sorted_conclusions = dict(
    #         sorted(conclusions.items(), key=lambda item: item[1]['certainty'], reverse=True)
    #     )

    #     # Audit Log execution
    #     try:
    #         diagnosis_results = [
    #             {
    #                 "disease_id": disease_id,
    #                 "disease_name": result["disease"].name_kh + (f" ({result['disease'].name_eng})" if result['disease'].name_eng else ""),
    #                 "certainty": round(result["certainty"] * 100, 2)
    #             }
    #             for disease_id, result in sorted_conclusions.items()
    #         ]
    #         log_audit(
    #             action="Diagnosis",
    #             table_name="diagnosis_history",
    #             record_id=0,
    #             before_data=None,
    #             after_data={
    #                 "description": "User diagnosed rice disease.",
    #                 "selected_symptoms": selected_symptom_ids,
    #                 "diagnosis_results": diagnosis_results
    #             }
    #         )
    #     except Exception as e:
    #         print(f"Audit Error: {e}")

    #     return sorted_conclusions, rule_trace, skipped_rules

    #Version 3
    @classmethod
    def infer(cls, selected_symptom_ids: List[int]) -> Tuple[Dict[int, dict], Dict[str, List[dict]], List[dict]]:
        """
        Infer diseases based on selected symptoms.
        Returns:
            conclusions: {disease_id: {"disease": DiseaseTable, "certainty": float}}
            rule_trace: applied rules per disease (keyed by str disease_id)
            skipped_rules: rules not satisfied
        """
        facts: Set[int] = set(selected_symptom_ids or [])
        conclusions: Dict[int, dict] = {}
        rule_trace: Dict[str, List[dict]] = {}
        skipped_rules: List[dict] = []

        # 1. Prefetch all active rules, diseases, and symptoms to avoid N+1 queries
        rules = RulesTable.query.filter_by(is_active=True).all() or []
        diseases = {d.id: d for d in DiseaseTable.query.all()}
        symptoms = {s.id: s for s in SymptomsTable.query.all()}

        # 2. Prefetch ALL active rule conditions at once
        all_conditions = RuleConditionsTable.query.filter_by(is_active=True).all() or []
        rule_conditions_map: Dict[int, List] = {}
        for cond in all_conditions:
            rule_conditions_map.setdefault(cond.rule_id, []).append(cond)

        # 3. Process each rule against user selected symptoms (facts)
        for rule in rules:
            disease = diseases.get(rule.disease_id)
            if not disease:
                continue

            # Get conditions required by this rule
            conditions = rule_conditions_map.get(rule.id, [])
            condition_ids = {c.symptom_id for c in conditions}
            if not condition_ids:
                continue

            # Find matching and missing symptoms
            matched_ids = condition_ids & facts
            unmatched_ids = condition_ids - facts
            matched_count = len(matched_ids)
            total_count = len(condition_ids)

            str_disease_id = str(disease.id)

            # Resolve symptom names for logging/explanation
            matched_names = [
                f"{symptoms[sid].name_kh} ({symptoms[sid].name_eng})"
                if symptoms[sid].name_eng
                else symptoms[sid].name_kh
                for sid in matched_ids if sid in symptoms
            ]
            # Resolve unmatched symptom names for logging/explanation
            unmatched_names = [
                f"{symptoms[sid].name_kh} ({symptoms[sid].name_eng})"
                if symptoms[sid].name_eng
                else symptoms[sid].name_kh
                for sid in unmatched_ids if sid in symptoms
            ]

            # 4. Evaluate rule match condition
            if matched_count > 0:
                rule_cf = float(getattr(rule, "certainty", 0.0) or 0.0)
                
                # Normalize certainty if stored as percentage (0 - 100)
                if rule_cf > 1.0:
                    rule_cf = rule_cf / 100.0

                # Calculate adjusted CF based on partial matching ratio
                adjusted_cf = rule_cf * (matched_count / total_count)

                # Initialize disease entry in conclusions if not exists
                if disease.id not in conclusions:
                    conclusions[disease.id] = {"disease": disease, "certainty": 0.0}
                
                if str_disease_id not in rule_trace:
                    rule_trace[str_disease_id] = []

                prev_cf = float(conclusions[disease.id]["certainty"])

                # Combine previous CF with this rule's contribution using MYCIN formula
                new_cf = cls.combine_cfs(prev_cf, adjusted_cf)
                conclusions[disease.id]["certainty"] = new_cf

                # Record rule application trace
                rule_trace[str_disease_id].append({
                    "rule_id": rule.id,
                    "matched": matched_names,
                    "unmatched": unmatched_names,
                    "cf_before": float(round(prev_cf, 4)),
                    "rule_cf": float(round(adjusted_cf, 4)),
                    "cf_after": float(round(new_cf, 4)),
                    "explanation": getattr(rule, "explanation", "") or ""
                })
            else:
                # Track rules that were not satisfied (skipped)
                current_disease_cf = conclusions.get(disease.id, {}).get("certainty", 0.0)
                
                skipped_rules.append({
                    "rule_id": rule.id,
                    "disease": disease.name_kh + (f" ({disease.name_eng})" if disease.name_eng else ""),
                    "missing": unmatched_names,
                    "unmatched": unmatched_names,
                    "cf_before": float(round(current_disease_cf, 4)),
                    "rule_cf": 0.0,
                    "cf_after": float(round(current_disease_cf, 4)),
                    "explanation": "No symptoms matched for this rule."
                })

        # 5. Sort conclusions descending by confidence score
        sorted_conclusions = dict(
            sorted(conclusions.items(), key=lambda item: item[1]['certainty'], reverse=True)
        )

        # 6. Audit Log execution
        try:
            diagnosis_results = [
                {
                    "disease_id": disease_id,
                    "disease_name": result["disease"].name_kh + (f" ({result['disease'].name_eng})" if result['disease'].name_eng else ""),
                    "certainty": round(result["certainty"] * 100, 2)
                }
                for disease_id, result in sorted_conclusions.items()
            ]
            log_audit(
                action="Diagnosis",
                table_name="diagnosis_history",
                record_id=0,
                before_data=None,
                after_data={
                    "description": "User diagnosed rice disease.",
                    "selected_symptoms": selected_symptom_ids,
                    "diagnosis_results": diagnosis_results
                }
            )
        except Exception as e:
            logger.error(f"Audit Error: {e}")

        return sorted_conclusions, rule_trace, skipped_rules


    # Version 1
    # @staticmethod
    # def explain_disease(disease_id: int, rule_trace: Dict[str, List[dict]]) -> List[dict]:
    #     # Make sure ID is string (keys in rule_trace are strings)
    #     disease_id = str(disease_id)

    #     return rule_trace.get(disease_id, [])

    # #Version 2
    # @staticmethod
    # def explain_disease(disease_id: int, rule_trace: Dict[str, List[dict]]) -> List[dict]:
    #     """
    #     Retrieves and sanitizes rule logs for a given disease ID.
    #     Ensures numerical values (cf_before, rule_cf, cf_after) are non-null floats.
    #     """
    #     if not rule_trace:
    #         return []

    #     # Check for both string and integer key representations
    #     str_id = str(disease_id)
    #     int_id = int(disease_id) if str_id.isdigit() else disease_id
        
    #     logs = rule_trace.get(str_id) or rule_trace.get(int_id) or []

    #     sanitized_logs = []
    #     for log in logs:
    #         sanitized_logs.append({
    #             "rule_id": log.get("rule_id", "N/A"),
    #             "matched": log.get("matched", []),
    #             "unmatched": log.get("unmatched", []),
    #             "cf_before": float(log.get("cf_before", 0.0) or 0.0),
    #             "rule_cf": float(log.get("rule_cf", 0.0) or 0.0),
    #             "cf_after": float(log.get("cf_after", 0.0) or 0.0),
    #             "explanation": log.get("explanation", "")
    #         })

    #     return sanitized_logs

    #Version 3
    @staticmethod
    def explain_disease(disease_id: int, rule_trace: Dict[str, List[dict]]) -> List[dict]:
        """
        Retrieves and sanitizes rule logs for a given disease ID.
        Ensures numerical values (cf_before, rule_cf, cf_after) are non-null floats,
        and converts certainty factors into percentages (0 - 100%) for clearer farmer/expert viewing.
        """
        if not rule_trace:
            return []

        # Check for both string and integer key representations
        str_id = str(disease_id)
        int_id = int(disease_id) if isinstance(disease_id, str) and disease_id.isdigit() else disease_id
        
        logs = rule_trace.get(str_id) or rule_trace.get(int_id) or []

        sanitized_logs = []
        for log in logs:
            # យកតម្លៃ CF មកគណនាជា % (គុណនឹង 100) ដើម្បីឱ្យងាយយល់ពេលបង្ហាញលើ UI
            cf_before = float(log.get("cf_before", 0.0) or 0.0)
            rule_cf = float(log.get("rule_cf", 0.0) or 0.0)
            cf_after = float(log.get("cf_after", 0.0) or 0.0)

            sanitized_logs.append({
                "rule_id": log.get("rule_id", "N/A"),
                "matched_symptoms": log.get("matched", []),       # ប្តូរឈ្មោះបន្តិចដើម្បីឱ្យកាន់តែច្បាស់
                "unmatched_symptoms": log.get("unmatched", []), # រោគសញ្ញាដែលខ្វះខាត
                "cf_before": round(cf_before, 4),               # រក្សាទុកតម្លៃដើម (0.0 - 1.0)
                "rule_cf": round(rule_cf, 4),
                "cf_after": round(cf_after, 4),
                "cf_before_percent": round(cf_before * 100, 2), # បន្ថែមជាទម្រង់ % ងាយស្រួលបង្ហាញ
                "rule_cf_percent": round(rule_cf * 100, 2),     
                "cf_after_percent": round(cf_after * 100, 2),   
                "explanation": log.get("explanation", "")
            })

        return sanitized_logs

    # ---- Backward compatible: allow optional rule_trace argument ----
    #Version 1
    # @staticmethod
    # def treatment_disease(disease_id: int, rule_trace=None) -> List[dict]:
    #     """
    #     Get active treatments for a disease.
    #     Treatments are ordered by priority.
    #     Lower priority number = higher recommendation.
    #     Example:
    #         priority 1 = Best recommendation
    #         priority 2 = Alternative
    #         priority 3 = Other option
    #     """
    #     treatments = (TreatmentTable.query.filter(
    #             TreatmentTable.disease_id == disease_id,
    #             TreatmentTable.is_active == True
    #         )
    #         .order_by(
    #             TreatmentTable.priority.asc(),
    #             TreatmentTable.id.asc()
    #         )
    #         .all()
    #     )
    #     return [
    #         {
    #             "id": t.id,
    #             "treatment_type": t.treatment_type,
    #             "method": t.method,
    #             "description": t.description,
    #             "image": t.image,
    #             "priority": t.priority
    #         }
    #         for t in treatments
    #     ]
    #Version 2
    @staticmethod
    def _certainty_as_percent(certainty):
        """Convert fractional confidence to percent, preserving percentage inputs."""
        if certainty is None:
            return None

        certainty = float(certainty)
        return certainty * 100 if 0.0 <= certainty <= 1.0 else certainty

    @staticmethod
    def treatment_disease(disease_id: int, certainty: float = None, rule_trace=None) -> List[dict]:
        """
        Get active treatments for a disease, optionally filtered by diagnostic certainty (min_cf).
        Treatments are ordered by priority.
        Lower priority number = higher recommendation.
        Example:
            priority 1 = Best recommendation
            priority 2 = Alternative
            priority 3 = Other option
        """
        query = TreatmentTable.query.filter(
            TreatmentTable.disease_id == disease_id,
            TreatmentTable.is_active == True
        )

        certainty_percent = DiagnosisService._certainty_as_percent(certainty)
        if certainty_percent is not None:
            query = query.filter(TreatmentTable.min_cf <= certainty_percent)

        treatments = query.order_by(
            TreatmentTable.priority.asc(),
            TreatmentTable.min_cf.desc(),
            TreatmentTable.id.asc()
        ).all()

        return [
            {
                "id": t.id,
                "treatment_type": t.treatment_type,
                "method": t.method,
                "description": t.description,
                "image": t.image,
                "priority": t.priority,
                "min_cf": float(t.min_cf or 0.0),                     # បន្ថែម min_cf
                "active_ingredient": t.active_ingredient or "N/A",   # បន្ថែមសារធាតុសកម្មថ្នាំ
                "phi_days": t.phi_days if t.phi_days is not None else "N/A", #រយៈពេលមុនប្រមូលផល
                "safety_precautions": t.safety_precautions or ""     #ការណែនាំសុវត្ថិភាព
            }
            for t in treatments
        ]

    #Version 1
    # @staticmethod
    # def prevention_disease(disease_id: int, rule_trace=None) -> List[dict]:
    #     """
    #     Get active prevention methods for a disease.
    #     """
    #     preventions = (
    #         PreventionTable.query
    #         .filter(
    #             PreventionTable.disease_id == disease_id,
    #             PreventionTable.is_active == True
    #         )
    #         .order_by(
    #             PreventionTable.priority.asc(),
    #             PreventionTable.id.asc()
    #         )
    #         .all()
    #     )
    #     return [
    #         {
    #             "id": p.id,
    #             "prevention_type": p.prevention_type,
    #             "method": p.method,
    #             "description": p.description,
    #             "priority": p.priority,
    #             "image": p.image
    #         }
    #         for p in preventions
    #     ]

    #Version 2
    @staticmethod
    def prevention_disease(disease_id: int = None, include_general: bool = True, rule_trace=None) -> List[dict]:
        """
        Get active prevention methods for a disease.
        Optionally includes general preventions (disease_id = NULL) when disease_id is provided,
        or fetches only general preventions if disease_id is None (Healthy Farm).
        """
        query = PreventionTable.query.filter(PreventionTable.is_active == True)

        if disease_id is not None:
            if include_general:
                # ទាញយកទាំងវិធីបង្ការជាក់លាក់របស់ជំងឺ និងវិធីបង្ការទូទៅ (disease_id = NULL) រួមបញ្ចូលគ្នា
                query = query.filter(
                    (PreventionTable.disease_id == disease_id) | (PreventionTable.disease_id.is_(None))
                )
            else:
                # ទាញយកតែវិធីបង្ការជាក់លាក់របស់ជំងឺនោះប៉ុណ្ណោះ
                query = query.filter(PreventionTable.disease_id == disease_id)
        else:
            # ករណីគ្មានជំងឺ (Healthy Farm) ទាញយកតែវិធីបង្ការទូទៅ
            query = query.filter(PreventionTable.disease_id.is_(None))

        preventions = query.order_by(
            PreventionTable.priority.asc(),
            PreventionTable.id.asc()
        ).all()

        return [
            {
                "id": p.id,
                "disease_id": p.disease_id,  #បន្ថែមដើម្បីងាយស្រួលសម្គាល់ថាជា General ឬ Specific
                "prevention_type": p.prevention_type,
                "method": p.method,
                "description": p.description,
                "priority": p.priority,
                "image": p.image
            }
            for p in preventions
        ]
    #Version 1
    # @staticmethod
    # def recommend_prevention(disease_id: int) -> dict | None:
    #     prevention = (
    #         PreventionTable.query
    #         .filter(
    #             PreventionTable.disease_id == disease_id,
    #             PreventionTable.is_active == True
    #         )
    #         .order_by(
    #             PreventionTable.priority.asc(),
    #             PreventionTable.id.asc()
    #         )
    #         .first()
    #     )
    #     if not prevention:
    #         return None
    #     return {
    #         "id": prevention.id,
    #         "prevention_type": prevention.prevention_type,
    #         "method": prevention.method,
    #         "description": prevention.description,
    #         "image": prevention.image,
    #         "priority": prevention.priority
    #     }
    #Version 2
    @staticmethod
    def recommend_prevention(disease_id: int = None) -> dict | None:
        """
        Return the highest-priority prevention method for a disease.
        If no specific disease ID is provided or found, it falls back 
        to the highest-priority general prevention (disease_id = NULL).
        """
        prevention = None

        # ១. ប្រសិនបើមាន disease_id ព្យាយាមរកវិធីបង្ការជាក់លាក់របស់ជំងឺនោះមុន
        if disease_id is not None:
            prevention = (
                PreventionTable.query
                .filter(
                    PreventionTable.disease_id == disease_id,
                    PreventionTable.is_active == True
                )
                .order_by(
                    PreventionTable.priority.asc(),
                    PreventionTable.id.asc()
                )
                .first()
            )

        # ២. ប្រសិនបើរកមិនឃើញ (ឬ disease_id ជា None) ត្រូវទាញយកវិធីសាស្ត្របង្ការទូទៅ (General Prevention)
        if not prevention:
            prevention = (
                PreventionTable.query
                .filter(
                    PreventionTable.disease_id.is_(None),
                    PreventionTable.is_active == True
                )
                .order_by(
                    PreventionTable.priority.asc(),
                    PreventionTable.id.asc()
                )
                .first()
            )

        # ៣. ប្រសិនបើរកអត់ឃើញសោះ គឺត្រឡប់តម្លៃ None
        if not prevention:
            return None

        return {
            "id": prevention.id,
            "disease_id": prevention.disease_id,  # បន្ថែមដើម្បីដឹងថាជា Specific ឬ General
            "prevention_type": prevention.prevention_type,
            "method": prevention.method,
            "description": prevention.description,
            "image": prevention.image,
            "priority": prevention.priority
        }
    #Version 1
    # @staticmethod
    # def recommend_treatment(disease_id: int) -> dict | None:
    #     """
    #     Return the highest-priority treatment for a disease.
    #     """
    #     treatment = (
    #         TreatmentTable.query
    #         .filter(
    #             TreatmentTable.disease_id == disease_id,
    #             TreatmentTable.is_active == True
    #         )
    #         .order_by(
    #             TreatmentTable.priority.asc(),
    #             TreatmentTable.id.asc()
    #         )
    #         .first()
    #     )
    #     if not treatment:
    #         return None
    #     return {
    #         "id": treatment.id,
    #         "treatment_type": treatment.treatment_type,
    #         "method": treatment.method,
    #         "description": treatment.description,
    #         "image": treatment.image,
    #         "priority": treatment.priority
    #     }

    #Version 2
    @staticmethod
    def recommend_treatment(disease_id: int, certainty: float = None) -> dict | None:
        """
        Return the highest-priority treatment for a disease,
        optionally filtered by diagnostic certainty (min_cf).
        """
        query = TreatmentTable.query.filter(
            TreatmentTable.disease_id == disease_id,
            TreatmentTable.is_active == True
        )

        certainty_percent = DiagnosisService._certainty_as_percent(certainty)
        if certainty_percent is not None:
            query = query.filter(TreatmentTable.min_cf <= certainty_percent)

        treatment = query.order_by(
            TreatmentTable.priority.asc(),
            TreatmentTable.min_cf.desc(),
            TreatmentTable.id.asc()
        ).first()

        if not treatment:
            return None

        return {
            "id": treatment.id,
            "treatment_type": treatment.treatment_type,
            "method": treatment.method,
            "description": treatment.description,
            "image": treatment.image,
            "priority": treatment.priority,
            "min_cf": float(treatment.min_cf or 0.0),                     # បន្ថែម min_cf
            "active_ingredient": treatment.active_ingredient or "N/A",   # បន្ថែមសារធាតុសកម្ម
            "phi_days": treatment.phi_days if treatment.phi_days is not None else "N/A", # រយៈពេលមុនប្រមូលផល
            "safety_precautions": treatment.safety_precautions or ""     # ការណែនាំសុវត្ថិភាព
        }

    # Version 1
    # @staticmethod
    # def get_treatment_recommendation(
    #     disease_id: int,
    #     certainty: float
    # ) -> dict:

    #     # =====================================================
    #     # GET BEST TREATMENT
    #     # =====================================================

    #     treatment = DiagnosisService.recommend_treatment(
    #         disease_id
    #     )

    #     # =====================================================
    #     # NO TREATMENT AVAILABLE
    #     # =====================================================

    #     if not treatment:

    #         return {
    #             "status": "no_treatment",
    #             "level": "none",
    #             "message": (
    #                 "No treatment recommendation is "
    #                 "available for this disease."
    #             ),
    #             "treatment": None,
    #             "warning": None
    #         }

    #     # =====================================================
    #     # HIGH CERTAINTY
    #     # =====================================================

    #     if certainty >= 0.70:

    #         return {
    #             "status": "recommended",
    #             "level": "high",
    #             "message": (
    #                 "This treatment is recommended "
    #                 "based on the diagnosis."
    #             ),
    #             "treatment": treatment,
    #             "warning": None
    #         }

    #     # =====================================================
    #     # MEDIUM CERTAINTY
    #     # =====================================================

    #     elif certainty >= 0.40:

    #         return {
    #             "status": "verify",
    #             "level": "medium",
    #             "message": (
    #                 "This treatment may be suitable, "
    #                 "but the diagnosis should be verified."
    #             ),
    #             "treatment": treatment,
    #             "warning": (
    #                 "Diagnosis confidence is moderate. "
    #                 "Please verify the symptoms before "
    #                 "applying treatment."
    #             )
    #         }
    #     # =====================================================
    #     # LOW CERTAINTY
    #     # =====================================================
    #     else:
    #         return {
    #             "status": "insufficient",
    #             "level": "low",
    #             "message": (
    #                 "The diagnosis confidence is too low "
    #                 "to strongly recommend treatment."
    #             ),
    #             "treatment": None,
    #             "warning": (
    #                 "Please select additional symptoms "
    #                 "or verify the diagnosis."
    #             )
    #         }
    #Version 2
    #@staticmethod
    # def get_treatment_recommendation(disease_id: int,certainty: float) -> dict:
    #     # =====================================================
    #     # GET BEST TREATMENT (បញ្ជូន certainty ទៅជាមួយដើម្បីត្រងតាម min_cf)
    #     # =====================================================
    #     treatment = DiagnosisService.recommend_treatment(disease_id,certainty)
    #     # =====================================================
    #     # NO TREATMENT AVAILABLE
    #     # =====================================================
    #     if not treatment:
    #         return {
    #             "status": "no_treatment",
    #             "level": "none",
    #             "message": (
    #                 "បច្ចុប្បន្ន មិនមានការណែនាំអំពីវិធីព្យាបាល "
    #                 "សម្រាប់ជំងឺនេះទេ ដោយផ្អែកលើកម្រិតភាពជឿជាក់ "
    #                 "នៃលទ្ធផលវិភាគបច្ចុប្បន្ន។"
    #             ),
    #             "treatment": None,
    #             "warning": None
    #         }
    #     # =====================================================
    #     # HIGH CERTAINTY (>= 70%)
    #     # =====================================================
    #     if certainty >= 0.70:
    #         return {
    #             "status": "recommended",
    #             "level": "high",
    #             "message": (
    #                 "ប្រព័ន្ធណែនាំឱ្យអនុវត្តវិធីព្យាបាលនេះ "
    #                 "ដោយសារលទ្ធផលវិភាគជំងឺមានកម្រិតភាពជឿជាក់ខ្ពស់។"
    #             ),
    #             "treatment": treatment,
    #             "warning": None
    #         }
    #     # =====================================================
    #     # MEDIUM CERTAINTY (40% - 69%)
    #     # =====================================================
    #     elif certainty >= 0.40:

    #         return {
    #             "status": "verify",
    #             "level": "medium",
    #             "message": (
    #                 "វិធីព្យាបាលនេះអាចសមស្របសម្រាប់ជំងឺដែលបានវិភាគ "
    #                 "ប៉ុន្តែអ្នកគួរតែពិនិត្យផ្ទៀងផ្ទាត់រោគសញ្ញា "
    #                 "និងលទ្ធផលវិភាគជាមុនសិន។"
    #             ),
    #             "treatment": treatment,
    #             "warning": (
    #                 "លទ្ធផលវិភាគមានកម្រិតភាពជឿជាក់មធ្យម។ "
    #                 "សូមពិនិត្យរោគសញ្ញាឱ្យបានច្បាស់លាស់ "
    #                 "និងសិក្សាការណែនាំអំពីសុវត្ថិភាពនៃការប្រើប្រាស់សារធាតុគីមី "
    #                 "មុនពេលអនុវត្តវិធីព្យាបាល។"
    #             )
    #         }
    #     # =====================================================
    #     # LOW CERTAINTY (< 40%)
    #     # =====================================================
    #     else:
    #         return {
    #             "status": "insufficient",
    #             "level": "low",
    #             "message": (
    #                 "លទ្ធផលវិភាគមានកម្រិតភាពជឿជាក់ទាបពេក "
    #                 "ដូច្នេះប្រព័ន្ធមិនអាចណែនាំឱ្យប្រើប្រាស់ថ្នាំគីមី "
    #                 "សម្រាប់ព្យាបាលជំងឺនេះដោយទំនុកចិត្តបានទេ។"
    #             ),
    #             # អាស្រ័យលើគោលនយោបាយប្រព័ន្ធ បើកម្រិតទាបពេក អាចបដិសេធមិនបង្ហាញថ្នាំគីមី ឬបង្ហាញត្រឹម Cultural ជំនួស
    #             "treatment": None,
    #             "warning": (
    #                 "សូមជ្រើសរើសរោគសញ្ញាបន្ថែម ដើម្បីឱ្យប្រព័ន្ធអាចវិភាគបានកាន់តែច្បាស់លាស់ "
    #                 "ឬពិគ្រោះជាមួយអ្នកជំនាញកសិកម្ម "
    #                 "ដើម្បីទទួលបានការធ្វើរោគវិនិច្ឆ័យត្រឹមត្រូវ។"
    #             )
    #         }
    #Version 3
    @staticmethod
    def _get(item, *keys, default=None):
        """Read the first available field from a dict or a model object."""
        for key in keys:
            value = item.get(key) if isinstance(item, dict) else getattr(item, key, None)
            if value is not None:
                return value
        return default

    @staticmethod
    def get_treatment_recommendation(disease_id: int, certainty: float) -> dict:
        """Return at most one treatment. certainty: 0.0 to 1.0."""
        try:
            certainty = float(certainty)
            if not 0.0 <= certainty <= 1.0:
                raise ValueError("Certainty must be between 0.0 and 1.0")

            # 1. Confidence level
            if certainty >= 0.70:
                level, status = "high", "recommended"
                message = (
                    "លទ្ធផលវិភាគមានកម្រិតភាពជឿជាក់ខ្ពស់។ "
                    "សូមពិនិត្យការណែនាំអំពីវិធីគ្រប់គ្រងជំងឺ "
                    "ដែលប្រព័ន្ធបានផ្តល់ជូន។"
                )
                warning = None
            elif certainty >= 0.40:
                level, status = "medium", "verify"
                message = (
                    "លទ្ធផលវិភាគមានកម្រិតភាពជឿជាក់មធ្យម។ "
                    "សូមពិនិត្យរោគសញ្ញាបន្ថែម និងផ្ទៀងផ្ទាត់លទ្ធផល "
                    "មុនពេលអនុវត្តការណែនាំ។"
                )
                warning = (
                    "សូមផ្ទៀងផ្ទាត់រោគសញ្ញា និងការណែនាំអំពីសុវត្ថិភាព "
                    "មុនពេលអនុវត្តវិធីគ្រប់គ្រងណាមួយ។"
                )
            else:
                level, status = "low", "insufficient"
                message = (
                    "លទ្ធផលវិភាគមានកម្រិតភាពជឿជាក់ទាប។ "
                    "មិនគួរចាត់ទុកថាជាការបញ្ជាក់ជំងឺច្បាស់លាស់ទេ។"
                )
                warning = (
                    "សូមជ្រើសរើសរោគសញ្ញាបន្ថែម ឬពិគ្រោះជាមួយអ្នកជំនាញកសិកម្ម។ "
                    "កុំប្រើថ្នាំគីមីដោយផ្អែកលើលទ្ធផល CF ទាបតែមួយមុខ។"
                )

            # 2. Active treatments for this disease
            rows = TreatmentTable.query.filter_by(
                disease_id=disease_id,
                is_active=True
            ).all()

            # 3. Keep those the CF qualifies for
            treatments = []
            for t in rows:
                min_cf = float(t.min_cf or 0.0)
                if min_cf > 1:  # stored as a percentage, e.g. 40
                    min_cf /= 100

                if certainty < min_cf:
                    continue

                treatment_type = (t.treatment_type or "").strip().lower()
                if certainty < 0.40 and treatment_type in CHEMICAL_TYPES:
                    continue

                treatments.append({
                    "id": t.id,
                    "method": t.method,
                    "treatment_type": t.treatment_type,
                    "description": t.description or "",
                    "image": t.image or "",
                    "active_ingredient": t.active_ingredient or "N/A",
                    "phi_days": t.phi_days if t.phi_days is not None else "N/A",
                    "safety_precautions": t.safety_precautions or "",
                    "priority": t.priority,
                    "min_cf": min_cf,
                    "diagnosis_cf": certainty
                })

            # 4. One treatment: priority 1 first, then the highest min_cf
            treatments.sort(key=lambda x: (x["priority"], -x["min_cf"], x["id"]))
            treatments = treatments[:1]

            if not treatments:
                status = "no_treatment"
                message = (
                    "បច្ចុប្បន្ន មិនមានការណែនាំអំពីវិធីគ្រប់គ្រង "
                    "ដែលបំពេញតាមលក្ខខណ្ឌកម្រិត CF សម្រាប់ជំងឺនេះទេ។"
                )

            return {
                "status": status,
                "level": level,
                "message": message,
                "diagnosis_cf": certainty,
                "treatments": treatments,
                "warning": warning
            }

        except Exception:
            logger.exception(
                "Treatment recommendation failed: disease_id=%s certainty=%r",
                disease_id, certainty
            )
            return {
                "status": "error",
                "level": "none",
                "message": "មានបញ្ហាក្នុងការទាញយកការណែនាំអំពីវិធីគ្រប់គ្រងជំងឺ។",
                "treatments": [],
                "warning": None
            }