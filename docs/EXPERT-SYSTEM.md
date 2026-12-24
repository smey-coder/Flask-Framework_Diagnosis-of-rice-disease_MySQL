# Expert System: Rice Disease Diagnosis

## 1. Overview
The symptom-based diagnosis module uses an IF–THEN rule-based expert system and Certainty Factor (CF) reasoning to identify possible rice diseases from symptoms selected by a user.

## 2. Main concepts
- **Knowledge base:** disease, symptom, rule, rule-condition, treatment, and prevention information.
- **Rule:** an IF–THEN statement representing expert knowledge.
- **Inference engine:** evaluates the selected symptoms against applicable rules.
- **Certainty Factor:** represents the degree of belief in a conclusion based on evidence and the system's knowledge model.
- **Rule trace:** records which rules matched or were skipped, where supported by the implementation.

## 3. Diagnosis workflow
1. Collect selected symptom IDs.
2. Validate that the IDs exist and are allowed.
3. Load relevant diseases, symptoms, rules, and rule conditions.
4. Evaluate rule conditions.
5. Generate candidate disease conclusions.
6. Calculate or combine CF values using the implemented method.
7. Apply configured display thresholds.
8. Return diagnosis details and eligible treatment/prevention guidance.
9. Save diagnosis history if enabled.

```mermaid
flowchart TD
    A[Farmer selects symptoms] --> B[Validate symptom IDs]
    B --> C[Load knowledge base]
    C --> D[Evaluate IF-THEN rules]
    D --> E{Any matching rules?}
    E -- No --> F[Return no sufficient match]
    E -- Yes --> G[Calculate / combine CF]
    G --> H[Apply configured threshold]
    H --> I[Build diagnosis results]
    I --> J[Show disease and guidance]
    J --> K[Save history if enabled]
```

## 4. Example rule
Illustrative only; actual rules must come from the expert-reviewed knowledge base.

```text
IF
    symptom_A is present
    AND symptom_B is present
THEN
    candidate_disease = disease_X
```

Document the actual rule ID, condition operators, weights, and disease conclusion from the database.

## 5. Certainty Factor
For two positive CF values, a commonly used combination formula is:

\[
CF_{combined}=CF_1+CF_2(1-CF_1)
\]

This formula applies to a particular positive-evidence combination case. Other cases, such as conflicting positive and negative evidence, require the appropriate formula used by the implementation.

If the application stores CF as a percentage, convert consistently between percentage and decimal representations. For example, 70% is represented as `0.70` in a decimal calculation.

## 6. Thresholds and recommendations
Document the actual configured values:
- Diagnosis display threshold: `REPLACE_WITH_ACTUAL_VALUE`
- Treatment display threshold: `REPLACE_WITH_ACTUAL_VALUE`
- Rule-level minimum CF: `REPLACE_WITH_ACTUAL_VALUE`

Do not infer a treatment recommendation solely from a displayed diagnosis percentage. The system should follow its validated rules and configured eligibility logic.

## 7. Output fields
Document the exact return structure of the inference function. The known implementation has used concepts such as:
- `conclusions`
- `rule_trace`
- `skipped_rules`

Confirm exact keys and nested fields in the current code before publishing an API contract.

## 8. Knowledge-base management
Experts or authorized administrators should review:
- Disease names and descriptions
- Symptom descriptions and translations
- Rule conditions and weights
- Treatment guidance
- Prevention guidance
- Source references and review dates

## 9. Validation and testing
Test at least:
- One symptom matching a rule
- Multiple symptoms matching a rule
- No matching rules
- Missing or invalid symptom IDs
- Multiple candidate diseases
- CF boundary values
- Conflicting evidence, if supported
- Threshold boundary behavior
- Treatment visibility rules
- Khmer and English display content

## 10. Scientific and agricultural review
Diagnosis and treatment information should be reviewed by qualified agricultural experts and supported by reliable references. The system provides decision support and should not be represented as a guaranteed diagnosis.
