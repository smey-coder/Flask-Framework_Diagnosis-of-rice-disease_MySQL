from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from extensions import db
from sqlalchemy.orm import synonym

class DiseaseTable(UserMixin, db.Model):
    __tablename__ ="tbl_diseases"

    id = db.Column(db.Integer, primary_key=True)
    name_kh = db.Column(db.String(200), unique=True, nullable=False)
    name_eng = db.Column(db.String(200), unique=True, nullable=True)
    # disease_name = synonym("name_kh")
    disease_type = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    severity_level = db.Column(db.String(100), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    is_new = db.Column(db.Boolean, default=True) 
    image = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    treatments = db.relationship("TreatmentTable", back_populates="disease", cascade="all, delete-orphan")
    preventions = db.relationship("PreventionTable", back_populates="disease", cascade="all, delete-orphan")
    def __repr__(self) -> str:
        return f"<Disease {self.name_kh}>"