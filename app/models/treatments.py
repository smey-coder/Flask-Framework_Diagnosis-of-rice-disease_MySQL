from datetime import datetime

from sqlalchemy import CheckConstraint
from extensions import db
from app.models.diseases import DiseaseTable


class TreatmentTable(db.Model):
    __tablename__ = "tbl_treatments"

    id = db.Column(db.Integer, primary_key=True)
    treatment_type = db.Column(db.String(200),nullable=False)
    disease_id = db.Column(db.Integer,db.ForeignKey("tbl_diseases.id",onupdate="CASCADE",ondelete="RESTRICT"),nullable=False)
    description = db.Column(db.Text, nullable=True)

    #កម្រិត CF និងសុវត្ថិភាពសម្រាប់ Hybrid Expert System
    min_cf = db.Column(db.Float, default=0.0, nullable=False)          # កម្រិត CF អប្បបរមាដែលត្រូវការ
    active_ingredient = db.Column(db.String(150), nullable=True)       # សារធាតុសកម្ម (សម្រាប់ថ្នាំគីមី)
    phi_days = db.Column(db.Integer, nullable=True)                    # រយៈពេលរង់ចាំមុនប្រមូលផល (PHI)

    safety_precautions = db.Column(db.Text, nullable=True)
    priority = db.Column(db.Integer,default=1,nullable=False)
    method = db.Column(db.String(255), nullable=False)
    image = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean,default=True,nullable=False)
    created_at = db.Column(db.DateTime,default=datetime.utcnow,nullable=False)
    updated_at = db.Column(db.DateTime,default=datetime.utcnow,onupdate=datetime.utcnow,nullable=False)

    # បន្ថែម CheckConstraint ក្នុង SQLAlchemy ផងដែរដើម្បីការពារពី phía Python
    __table_args__ = (
        CheckConstraint('min_cf >= 0.0 AND min_cf <= 100.0', name='chk_min_cf_range'),
    )
    disease = db.relationship("DiseaseTable",back_populates="treatments")

    def __repr__(self):
        return f"<Treatment {self.method} (Min CF: {self.min_cf}%)>"