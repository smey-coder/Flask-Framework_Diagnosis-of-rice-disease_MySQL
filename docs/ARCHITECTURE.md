# System Architecture

## 1. Overview
**Rice Disease Diagnosis and Farm Management System** is a web application intended to support rice farmers and agricultural experts. The documented technology stack is Python/Flask, MySQL, HTML/CSS/JavaScript, and Bootstrap.

The system contains two distinct diagnosis approaches:
1. **Rule-based expert diagnosis** using IF–THEN rules and Certainty Factor (CF).
2. **AI image-based diagnosis** using DINOv2 feature extraction and a trained classifier (planned/in development).

> Keep the implementation status accurate. Mark components as implemented, in progress, or planned based on the current source code.

## 2. High-level architecture

```mermaid
flowchart TD
    U[Admin / Expert / Farmer] --> UI[Web Browser]
    UI --> FL[Flask Application]
    FL --> AUTH[Authentication & Authorization]
    FL --> EXP[Expert System Service]
    FL --> FARM[Farm Management Service]
    FL --> HIST[Diagnosis History Service]
    FL --> DB[(MySQL Database)]
    EXP --> RULES[IF-THEN Rules + CF]
    RULES --> DB
    FL -. planned .-> IMG[Image Upload Service]
    IMG -. planned .-> DINO[DINOv2 Feature Extractor]
    DINO -. planned .-> CLS[Trained Classifier]
    CLS -. planned .-> DB
```

## 3. Main components

| Component | Responsibility |
|---|---|
| Web UI | Displays pages and collects user input |
| Flask application | Handles HTTP requests, validation, business logic, and responses |
| Authentication | Authenticates users and manages sessions |
| Authorization | Checks roles and permissions before protected actions |
| Expert System | Evaluates selected symptoms against rules and calculates CF |
| Farm Management | Manages farms, fields, crop records, and monitoring data |
| Diagnosis History | Stores and retrieves diagnosis records |
| AI Detection | Planned/in-development image inference pipeline |
| MySQL | Persistent storage for application data |

## 4. User roles
- **Admin:** manages users, roles, permissions, and system configuration.
- **Expert:** manages or reviews disease knowledge, symptoms, rules, treatments, and prevention information according to assigned permissions.
- **Farmer:** performs diagnosis and uses permitted farm-management functions.

Actual permissions must be verified against the application's role-permission configuration.

## 5. Diagnosis workflows

### 5.1 Symptom-based expert diagnosis
1. User selects observed symptoms.
2. Flask validates the submitted symptom identifiers.
3. The inference service loads applicable rules and conditions.
4. Matching rules produce candidate disease conclusions.
5. The CF logic combines evidence according to the implemented algorithm.
6. The application returns diagnosis results and eligible treatment/prevention information.
7. The result may be saved to diagnosis history.

```mermaid
sequenceDiagram
    participant Farmer
    participant Flask
    participant Engine as Expert Engine
    participant DB as MySQL
    Farmer->>Flask: Submit selected symptoms
    Flask->>Flask: Validate request and permission
    Flask->>Engine: infer(symptom_ids)
    Engine->>DB: Read rules, conditions, symptoms, diseases
    DB-->>Engine: Knowledge-base records
    Engine-->>Flask: Conclusions, CF, rule trace
    Flask->>DB: Save history (if enabled)
    Flask-->>Farmer: Diagnosis result
```

### 5.2 Image-based AI diagnosis
The intended workflow is upload validation → image preprocessing → DINOv2 feature extraction → trained classifier → prediction result → disease information lookup → history storage.

This workflow must be labelled **planned/in development** until the model and endpoint are integrated and tested. AI prediction confidence is not the same as expert-system Certainty Factor; do not combine them without a validated method.

## 6. Data flow
- User input is validated by the Flask application.
- Business logic is executed in application services.
- Database reads/writes use the project's configured database layer.
- Uploaded files must be validated and stored using a controlled storage policy.
- Secrets and environment-specific settings must be supplied through environment variables, not committed to Git.

## 7. Security considerations
- Enforce authentication for protected pages and endpoints.
- Enforce authorization on the server side; hiding a UI control is not sufficient.
- Hash passwords using a secure password-hashing method.
- Protect state-changing requests against CSRF where applicable.
- Validate and limit uploaded file types and sizes.
- Use parameterized database queries or a safe ORM.
- Keep secret keys, database passwords, and OAuth credentials out of source control.
- Use HTTPS in production.
- Avoid exposing stack traces or secrets in production error responses.

## 8. Reliability and operations
Document the actual deployment topology, backup schedule, logging, monitoring, and recovery process here. Do not claim automated backups or monitoring unless configured.

## 9. Design decisions and status
| Feature | Status | Notes |
|---|---|---|
| Flask web application | Implemented | Verify against current branch |
| MySQL persistence | Implemented | Verify active database configuration |
| IF–THEN + CF diagnosis | Implemented | Document exact formula and thresholds in `EXPERT-SYSTEM.md` |
| Farm management | Implemented/in progress | Confirm available modules |
| DINOv2 image detection | Planned/in progress | Confirm trained model and integration |
| IoT integration | Planned unless implemented | Document separately if added |

## 10. Maintenance
Update this document whenever a major component, data flow, security boundary, or deployment topology changes.
