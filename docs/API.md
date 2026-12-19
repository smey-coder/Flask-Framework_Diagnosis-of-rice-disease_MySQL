# API Reference

## 1. Overview
This document describes the HTTP interface exposed by the Flask application.

> **Important:** The exact route paths, methods, request fields, and response schemas must be copied from the current Flask route definitions. The examples below are documentation templates, not claims that these endpoints already exist.

## 2. API conventions
- Base URL (local example): `http://127.0.0.1:5000`
- Content type for JSON requests: `application/json`
- Use HTTPS in production.
- Protected routes must enforce authentication and authorization on the server.
- Use consistent status codes and response formats.

## 3. Endpoint inventory
Fill this table from the actual Flask routes:

| Method | Endpoint | Purpose | Authentication |
|---|---|---|---|
| `GET` | `CONFIRM_FROM_CODE` | List or retrieve resource | Confirm |
| `POST` | `CONFIRM_FROM_CODE` | Create or submit resource | Confirm |
| `PUT/PATCH` | `CONFIRM_FROM_CODE` | Update resource | Confirm |
| `DELETE` | `CONFIRM_FROM_CODE` | Delete resource | Confirm |

Suggested endpoint groups to document if implemented:
- Authentication and user management
- Disease and symptom knowledge
- Expert diagnosis
- Diagnosis history
- Farm and field management
- Crop monitoring
- Image-based AI diagnosis

## 4. Example request/response format
The following is an illustrative contract only. Replace it with the actual route and schema.

### Example: symptom diagnosis
Illustrative request:

```http
POST /REPLACE-WITH-ACTUAL-DIAGNOSIS-ROUTE
Content-Type: application/json
```

```json
{
  "symptom_ids": [1, 2, 3]
}
```

Illustrative response:

```json
{
  "success": true,
  "data": {
    "diagnoses": [],
    "message": "Replace with the actual response structure"
  }
}
```

Do not expose internal stack traces, database credentials, or sensitive information in API responses.

## 5. Status codes
Use only codes that match the application's actual behavior.

| Code | Meaning |
|---|---|
| `200` | Request succeeded |
| `201` | Resource created |
| `400` | Invalid request |
| `401` | Authentication required or failed |
| `403` | Authenticated but not permitted |
| `404` | Resource not found |
| `409` | Conflict |
| `422` | Validation error, if used |
| `500` | Unexpected server error |

## 6. Authentication and authorization
Document:
- Session, token, or OAuth mechanism actually used.
- Login/logout routes.
- Session expiration and cookie settings.
- Role and permission requirements for each protected endpoint.
- CSRF protection for cookie-authenticated state-changing requests.

## 7. File upload endpoints
If image upload is implemented, document:
- Actual route and HTTP method.
- Accepted file formats.
- Maximum file size.
- Validation rules.
- Storage location and retention policy.
- Response format and error cases.

## 8. Error response format
Document the real error schema. A consistent example could be:

```json
{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "A human-readable explanation"
  }
}
```

## 9. How to verify routes
Inspect Flask route declarations and registered blueprints. For example:

```bash
flask --app run routes
```

Use the correct Flask application import path for this repository. Update this reference whenever an endpoint changes.
