# Testing Guide

## 1. Purpose
Testing verifies that the Rice Disease application behaves as expected and that changes do not break existing features.

## 2. Test levels
- **Unit tests:** test individual functions and services.
- **Integration tests:** test interactions between Flask, the database, and application services.
- **System tests:** test complete user workflows.
- **Acceptance tests:** confirm the system meets agreed user and project requirements.
- **Security tests:** verify authentication, authorization, input validation, and upload handling.

## 3. Test environment
Document:
- Python version
- Dependency versions
- Test database name
- Environment variables
- Dataset/model version for AI tests
- How to reset test data

Use a separate test database. Never run destructive tests against production data.

## 4. Run tests
If the project uses pytest:

```bash
pytest
```

With coverage, if `pytest-cov` is installed:

```bash
pytest --cov=app --cov-report=term-missing
```

Replace `app` with the actual package path. If the project uses another test runner, document its real command.

## 5. Functional test checklist

### Authentication and roles
- [ ] Valid user can sign in
- [ ] Invalid credentials are rejected
- [ ] Logout works
- [ ] Protected pages require authentication
- [ ] Unauthorized roles cannot perform restricted actions

### Expert diagnosis
- [ ] Valid symptom selections are accepted
- [ ] Invalid symptom IDs are rejected safely
- [ ] Matching rules produce expected conclusions
- [ ] No-match case is handled
- [ ] CF calculation matches independently calculated test cases
- [ ] Threshold boundaries behave correctly
- [ ] Treatment and prevention visibility follows configured logic
- [ ] Diagnosis history is saved and displayed correctly

### Farm management
- [ ] Authorized user can create and view farm records
- [ ] Field records are linked to the correct farm
- [ ] Crop records and monitoring records validate required fields
- [ ] Users cannot access another user's restricted records

### AI image detection (when implemented)
- [ ] Supported image format is accepted
- [ ] Unsupported and oversized files are rejected
- [ ] Corrupted images are handled safely
- [ ] Preprocessing matches training
- [ ] Model loads successfully
- [ ] Class mapping is correct
- [ ] Prediction output is handled for low-confidence cases
- [ ] Detection history is stored correctly, if supported

## 6. Test case template

| ID | Feature | Steps/Input | Expected result | Actual result | Status |
|---|---|---|---|---|---|
| TC-001 | Login | Submit valid credentials | User is authenticated | Fill during test | Not run |
| TC-002 | Diagnosis | Submit known symptom combination | Expected rule result | Fill during test | Not run |

## 7. Defect reporting
For each defect, record:
- Environment and application version
- Steps to reproduce
- Expected behavior
- Actual behavior
- Screenshots/logs with secrets and personal data removed
- Severity and priority

## 8. Release gate
Do not approve a release until required tests pass, critical defects are addressed, and the test results are recorded.
