# Deployment Guide

## 1. Overview
This guide is a deployment checklist for the Flask and MySQL application. Commands and settings must be adapted to the actual server, operating system, WSGI server, and database setup.

## 2. Prerequisites
- Supported Python version
- MySQL server
- Git
- Production WSGI server (for example, Gunicorn on Linux)
- Reverse proxy and HTTPS configuration (for example, Nginx)
- Environment variables configured securely

XAMPP is suitable for local development but should not automatically be treated as the production deployment architecture.

## 3. Obtain the source code

```bash
git clone YOUR_REPOSITORY_URL
cd YOUR_PROJECT_DIRECTORY
```

For deployment, check out the approved release tag or deployment branch according to the team's release policy.

## 4. Python environment

```bash
python -m venv venv
```

Linux/macOS:

```bash
source venv/bin/activate
```

Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## 5. Environment configuration
Create environment variables using the deployment platform's secret manager or a protected environment file.

Example variable names (confirm the names expected by the application):

```env
SECRET_KEY=REPLACE_WITH_SECURE_SECRET
DB_HOST=localhost
DB_PORT=3306
DB_USER=APP_DATABASE_USER
DB_PASSWORD=REPLACE_WITH_SECRET
DB_NAME=db_diagnosis_rice_disease
```

Never commit real secrets to Git.

## 6. Database setup
1. Create a dedicated database and application user.
2. Grant only the required privileges.
3. Apply the project's verified migrations or SQL initialization script.
4. Confirm the application can connect.
5. Back up the database before production schema changes.

## 7. Production application server
Use the WSGI entry point and server command appropriate to the repository. Example only:

```bash
gunicorn "YOUR_FLASK_ENTRYPOINT:app"
```

Replace the placeholder with the real import path and application object. Do not use Flask's development server as the production server.

## 8. Reverse proxy and HTTPS
Configure the reverse proxy to:
- Forward requests to the WSGI server.
- Serve HTTPS using valid certificates.
- Set appropriate request-size limits.
- Forward required proxy headers securely.
- Avoid exposing internal service ports publicly.

## 9. Static files and uploads
Document whether static files are served by Flask, a reverse proxy, or object storage. Define upload limits, access control, retention, backup, and cleanup policies.

## 10. Deployment checklist
- [ ] Approved commit or release tag selected
- [ ] Dependencies installed
- [ ] Environment variables configured
- [ ] Database and least-privilege user created
- [ ] Migrations applied
- [ ] Production secret configured
- [ ] Debug mode disabled
- [ ] HTTPS enabled
- [ ] WSGI process managed by a service manager
- [ ] Logs and health checks configured
- [ ] Backup and restore procedure tested
- [ ] Smoke tests passed
- [ ] Rollback procedure documented

## 11. Rollback
Document the exact process for returning to the previous release. Include application artifact/version rollback and database migration compatibility. Never assume that reverting application code automatically reverses database changes.
