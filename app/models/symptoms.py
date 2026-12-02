from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from extensions import db
from sqlalchemy.orm import synonym

class SymptomsTable(UserMixin, db.Model):
    __tablename__ ="tbl_symptoms"

    id = db.Column(db.Integer, primary_key=True)
    name_kh = db.Column(db.String(200), unique=True, nullable=False)
    name_eng = db.Column(db.String(200), unique=True, nullable=True)
    symptom_name = synonym("name_kh")
    image = db.Column(db.String(255), nullable=True)  # បន្ថែម Column នេះ
    symptom_group = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self) -> str:
        return f"<Symptoms {self.name_kh}>"