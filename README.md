# 🌾 Rice Disease Diagnosis and Farm Management System

A web-based expert system designed to help farmers identify rice diseases, understand disease symptoms, and manage rice farming activities through a centralized platform.

The system uses an **IF–THEN Rule-Based Expert System** with the **Certainty Factor (CF) method** to analyze selected symptoms and provide possible disease diagnoses, treatments, and prevention recommendations.

---

## 📌 Project Overview

**Rice Disease Diagnosis and Farm Management System** is a web application developed to support rice farmers in Cambodia by providing accessible rice disease diagnosis and farm management information.

The system allows farmers to select rice symptoms and receive diagnosis results based on a knowledge base maintained by experts.

It also provides farm and field management features to help users monitor rice cultivation activities.

### Main Objectives

- Help farmers identify possible rice diseases.
- Provide diagnosis results based on expert knowledge.
- Display recommended treatments and prevention methods.
- Manage farms, fields, and rice cultivation information.
- Maintain diagnosis history for future reference.
- Support better agricultural decision-making.

---

## ✨ Features

### 1. Rice Disease Diagnosis
- Symptom-based disease diagnosis.
- IF–THEN rule-based inference engine.
- Certainty Factor (CF) calculation.
- Display possible diseases and confidence values.
- Show disease descriptions and symptoms.
- Provide treatment and prevention recommendations.

### 2. Farm Management
- Manage farm information.
- Manage field information.
- Manage rice varieties.
- Track rice growth stages.
- Monitor crop conditions.
- Record harvest information.

### 3. Diagnosis History
- Save diagnosis records.
- View previous diagnosis results.
- Track disease diagnosis status.
- Review treatment history.

### 4. User and Role Management
- Admin management.
- Expert management.
- Farmer management.
- Role-based permissions.
- Authentication and authorization.

### 5. AI-Based Rice Disease Detection (Planned / In Development)
- Upload rice leaf images.
- Extract image features using DINOv2.
- Classify rice disease images using a trained machine learning classifier.
- Display predicted disease and AI prediction confidence.
- Store image detection history.

> Note: AI image detection is a separate diagnosis approach from the rule-based expert system. AI prediction confidence and Expert System Certainty Factor are different measurements and should not be directly combined without a validated method.

---

## 🛠️ Technologies Used

| Category | Technologies |
|---|---|
| Backend | Python, Flask |
| Frontend | HTML, CSS, JavaScript, Bootstrap |
| Database | MySQL |
| Database Management | phpMyAdmin |
| Local Development | XAMPP |
| Authentication | Flask Authentication / Authlib |
| Expert System | IF–THEN Rules, Certainty Factor |
| AI Model (Planned) | DINOv2, PyTorch |
| Machine Learning (Planned) | Scikit-learn |
| Model Storage (Planned) | Joblib |
| Version Control | Git |
| Repository Hosting | GitHub |

---

## 🏗️ System Architecture

```text
                   USER
                     |
                     v
              Web Application
                     |
              Flask Backend
                     |
          +----------+----------+
          |                     |
          v                     v
   Expert System           Farm Management
          |                     |
          v                     v
   IF-THEN Rules            MySQL Database
          |
          v
   Certainty Factor
          |
          v
   Diagnosis Results
          |
          v
   Treatment & Prevention


     AI Image Detection (Planned)
                     |
              Upload Image
                     |
                     v
                MobileNetV3
             Feature Extraction
                     |
                     v
          Trained ML Classifier
                     |
                     v
            Prediction Result
```

---

## 📂 Project Structure

Example structure (your actual folders may differ):

```text
rice-disease-system/
│
├── app/
│   ├── __init__.py
│   ├── routes/
│   ├── models/
│   ├── services/
│   ├── templates/
│   └── static/
│
├── config/
│   └── config.py
│
├── migrations/
│
├── uploads/
│
├── instance/
│
├── tests/
│
├── .env.example
├── .gitignore
├── requirements.txt
├── run.py
└── README.md
```

> Adjust this structure to match your actual project directories.

---

## ⚙️ Installation and Setup

### Prerequisites

Install the following software:

- Python 3.10 or newer (use the version supported by your dependencies).
- MySQL.
- XAMPP (optional, for local MySQL and phpMyAdmin).
- Git.
- Visual Studio Code or another code editor.

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR-USERNAME/rice-disease-system.git
```

Move into the project folder:

```bash
cd rice-disease-system
```

### 2. Create a Virtual Environment

```bash
python -m venv venv
```

Activate it on Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

Or Windows CMD:

```cmd
venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file in the project root.

Example:

```env
SECRET_KEY=your_secret_key

DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=
DB_NAME=db_diagnosis_rice_disease

```

Use your actual database configuration. Do not commit `.env` or real credentials to GitHub.

### 5. Create the Database

Open phpMyAdmin:

```text
http://localhost/phpmyadmin
```

Create a database with the configured name:

```sql
CREATE DATABASE db_diagnosis_rice_disease
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;
```

Import the project's database SQL file if one is provided.

### 6. Run the Application

Depending on the project's entry point, run:

```bash
python run.py
```

Or, if configured to use Flask CLI:

```bash
flask --app run run --debug
```

Open the application in your browser:

```text
http://127.0.0.1:5000
```

---

## 🧠 Expert System Methodology

The system uses a rule-based approach to diagnose rice diseases.

### IF–THEN Rule Example

```text
IF
    Symptom A = True
    AND Symptom B = True
    AND Symptom C = True

THEN
    Possible Disease = Rice Blast
```

### Certainty Factor Formula

For two positive certainty factors:

\[
CF_{combine}=CF_1+CF_2(1-CF_1)
\]

Where:

- `CF1` = First certainty factor.
- `CF2` = Second certainty factor.
- `CFcombine` = Combined certainty factor.

The result represents the system's certainty in a diagnosis based on the selected rules and evidence.

---

## 🌱 Supported Rice Disease Information

The knowledge base can contain rice diseases such as:

- Rice Blast
- Brown Spot
- Bacterial Leaf Blight
- Sheath Blight
- Rice Tungro
- Other rice diseases maintained in the database.

Disease information, treatments, and prevention recommendations should be reviewed and validated by agricultural experts.

---

## 🌿 User Roles

| Role | Responsibilities |
|---|---|
| Admin | Manage users, roles, permissions, and system data. |
| Expert | Manage disease knowledge, symptoms, rules, treatments, and prevention information. |
| Farmer | Perform diagnosis, manage farm information, and view diagnosis history. |

---

## 🌿 Development Workflow

This project uses Git and GitHub for version control and team collaboration.

### Branch Strategy

```text
main
  |
  └── develop
        |
        ├── feature/login
        ├── feature/ai-detection
        ├── feature/farm-management
        ├── feature/diagnosis
        └── hotfix/bug-fix
```

### Create a Feature Branch

```bash
git switch develop
git pull origin develop

git switch -c feature/ai-image-detection
```

### Commit Changes

```bash
git add .
git commit -m "feat(ai): add rice disease image detection"
```

### Push to GitHub

```bash
git push -u origin feature/ai-image-detection
```

Then create a **Pull Request (PR)** to merge your feature branch into `develop`.

### Commit Message Convention

Examples:

```text
feat: add rice disease diagnosis
feat(farm): add farm management
fix: correct certainty factor calculation
docs: update project README
refactor: improve inference engine
test: add diagnosis unit tests
```

---

## 🔒 Security Notes

- Never upload passwords, API keys, or secret credentials.
- Keep `.env` out of Git.
- Validate uploaded image files.
- Restrict access according to user roles and permissions.
- Use secure authentication and password hashing.
- RBAC 
- Back up the database regularly.

---

## 🚀 Future Improvements

- AI-Based Rice Disease Detection Using MobileNetV3.
- Improve disease image dataset quality.
- Add expert verification for AI predictions.
- Add agricultural IoT sensor integration.
- Add weather and crop monitoring.
- Improve mobile responsiveness.
- Add Khmer and English language support.
- Develop additional farm management reports.

---

## 🎓 Project Information

**Project Name:** Rice Disease Diagnosis and Farm Management System

**Project Type:** Web-Based Expert System

**Domain:** Smart Agriculture

**Development Framework:** Flask (Python)

**Database:** MySQL

**Purpose:** Rice disease diagnosis and farm management support.

**Target Users:** Cambodian rice farmers, agricultural experts, and administrators.

---

## 👨‍💻 Contributors

Add your project team members here:

| No. | Name | Role |
|---|---|---|
| 1 | Member 1 | Software Engineering  |
| 2 | Member 2 | Frontend Developer    |
| 3 | Member 3 | Dackend Developer     |
| 4 | Member 4 | AI / Machine Learning |

---

## 📄 License

This project is developed for academic and agricultural research purposes.

Add a formal license if you intend to distribute or reuse the project publicly.


## 📚 See Also

- [**ARCHITECTURE.md**](docs/ARCHITECTURE.md) — System architecture, components, data flow, roles, and security.
- [**DATABASE.md**](docs/DATABASE.md) — MySQL schema, tables, relationships, and ERD.
- [**API.md**](docs/API.md) — Flask REST API endpoints, requests, responses, and errors.
- [**EXPERT-SYSTEM.md**](docs/EXPERT-SYSTEM.md) — IF–THEN rules, inference workflow, and Certainty Factor.
- [**AI-IMAGE-DETECTION.md**](docs/AI-IMAGE-DETECTION.md) — DINOv2 image feature extraction and classifier workflow.
- [**DEPLOYMENT.md**](docs/DEPLOYMENT.md) — Environment, database, and production deployment checklist.
- [**GIT-WORKFLOW.md**](docs/GIT-WORKFLOW.md) — Branch strategy, commits, pull requests, and code review.
- [**TESTING.md**](docs/TESTING.md) — Unit, integration, functional, and acceptance testing.
- [**USER-GUIDE.md**](docs/USER-GUIDE.md) — Instructions for admins, experts, and farmers.
- [**CHANGELOG.md**](CHANGELOG.md) — Project changes and release history.
