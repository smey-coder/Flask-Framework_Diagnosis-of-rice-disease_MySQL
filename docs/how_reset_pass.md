# Gmail OTP Password Reset – Flask

## 1. Project Overview

This feature allows users to reset their forgotten passwords securely using a One-Time Password (OTP) sent to their registered Gmail account.

The system uses:
- **Python Flask** – Backend framework.
- **Flask-Mail** – Send OTP emails through Gmail SMTP.
- **Google App Password** – Authenticate the application with Gmail.
- **MySQL** – Store user information and OTP verification data.
- **Werkzeug Security** – Hash new passwords before saving them.

## 2. System Workflow

The password reset process follows these steps:

1. User clicks **Forgot Password** on the login page.
2. User enters their registered email address.
3. System checks whether the email exists.
4. Flask generates a random 6-digit OTP.
5. Flask sends the OTP to the user's Gmail account.
6. User enters the OTP received by email.
7. System verifies the OTP and checks its expiration time.
8. If verification succeeds, the user can create a new password.
9. Flask hashes the new password.
10. System updates the password in MySQL.
11. User can log in using the new password.

## 3. Project Requirements

Make sure the following software is installed:

- Python 3.x
- Flask
- MySQL / XAMPP
- phpMyAdmin
- Gmail Account
- Google App Password

## 4. Install Required Packages

Open the terminal in your Flask project directory.

```bash
pip install Flask Flask-Mail python-dotenv PyMySQL
```

If your project already has a `requirements.txt`, add the required packages there.

## 5. Generate Google App Password

A Google App Password allows your Flask application to send emails using Gmail SMTP.

### Step 1: Open Google Account Security

https://myaccount.google.com/security

### Step 2: Enable 2-Step Verification

Enable 2-Step Verification for your Google account.

### Step 3: Generate App Password

Open:

https://myaccount.google.com/apppasswords

### Step 4: Create App Password

1. Enter an application name, for example: `Rice Disease System`.
2. Generate the App Password.
3. Copy the generated 16-character password.
4. Store it securely in your environment configuration.

**Important:** Never share your Google App Password or upload it to GitHub.

## 6. Configure Environment Variables

Create a `.env` file in your project root directory.

```env
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USE_TLS=True

MAIL_USERNAME=your_email@gmail.com
MAIL_PASSWORD=your_google_app_password
```

Replace the example values with your Gmail address and generated App Password.

Add `.env` to `.gitignore`:

```gitignore
.env
```

## 7. Configure Flask-Mail

Configure Flask-Mail in your Flask application.

Example:

```python
from flask_mail import Mail

app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = os.getenv('MAIL_USERNAME')
app.config['MAIL_PASSWORD'] = os.getenv('MAIL_PASSWORD')

mail = Mail(app)
```

Load environment variables using `python-dotenv`.

## 8. Database Design

The password reset feature requires temporary OTP verification data.

Recommended table:

### tbl_password_resets

| Column | Data Type | Description |
|---|---|---|
| id | INT | Primary key |
| user_id | INT | User reference |
| otp_hash | VARCHAR(255) | Hashed OTP |
| expires_at | DATETIME | OTP expiration |
| is_verified | BOOLEAN | Verification status |
| attempts | INT | Verification attempts |
| created_at | DATETIME | Creation timestamp |

Use a foreign key referencing your existing user table.

Do not store OTP codes as plain text.

## 9. Recommended Backend Structure

Organize the feature into separate files:

```text
Rice-Disease-System/
│
├── app/
│   ├── models/
│   │   ├── user.py
│   │   └── password_reset.py
│   │
│   ├── routes/
│   │   └── password_reset.py
│   │
│   ├── templates/
│   │   └── auth/
│   │       ├── forgot_password.html
│   │       ├── verify_otp.html
│   │       └── reset_password.html
│   │
│   └── services/
│       └── email_service.py
│
├── .env
├── .gitignore
├── config.py
├── requirements.txt
└── run.py
```

## 10. Main Features to Implement

### A. Forgot Password

- Accept registered email.
- Validate email format.
- Generate a random 6-digit OTP.
- Store a hashed OTP with an expiration time.
- Send OTP through Gmail.

### B. Verify OTP

- Accept the 6-digit OTP.
- Compare it with the stored OTP hash.
- Check expiration time.
- Limit incorrect attempts.
- Mark the OTP as verified.

### C. Reset Password

- Allow users to enter a new password.
- Confirm the new password.
- Validate password strength.
- Hash the new password using Werkzeug.
- Update the user's password in MySQL.
- Invalidate the OTP and reset token.

## 11. OTP Security Recommendations

| Security Feature | Recommended Implementation |
|---|---|
| OTP Length | 6 digits |
| OTP Expiration | 5 minutes |
| Maximum Attempts | 5 attempts |
| Resend OTP | 60-second cooldown |
| OTP Storage | Hashed OTP |
| Password Storage | Werkzeug password hashing |
| Email Protection | Avoid revealing whether an email exists |
| Reset Token | Single-use and short-lived |
| Session Security | Invalidate existing sessions after reset |

## 12. Testing

Test the following scenarios:

- [ ] User enters a registered Gmail address.
- [ ] User receives the OTP email.
- [ ] Correct OTP is accepted.
- [ ] Incorrect OTP is rejected.
- [ ] Expired OTP is rejected.
- [ ] Too many incorrect attempts are blocked.
- [ ] Resend OTP works correctly.
- [ ] User can reset their password.
- [ ] New password is stored as a hash.
- [ ] User can log in with the new password.
- [ ] Old OTP cannot be reused.

## 13. Run the Project

Start your Flask application:

```bash
python run.py
```

Open your browser:

```text
http://127.0.0.1:5000
```

Navigate to the Login page and click **Forgot Password**.

## 14. Expected Result

After successful implementation, users can:

1. Request a password reset.
2. Receive a verification code through Gmail.
3. Verify their identity.
4. Create a new password.
5. Log in securely using their updated password.

---

**Project:** Rice Disease Diagnosis and Farm Management System

**Feature:** Gmail OTP Password Reset

**Backend:** Python Flask

**Database:** MySQL

**Email Service:** Gmail SMTP

**Authentication:** OTP Email Verification