from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from extensions import db
from app.models.diseases import DiseaseTable

class PreventionTable(db.Model):
    __tablename__ ="tbl_preventions"

    id = db.Column(db.Integer, primary_key=True)
    #កែសម្រួលទី១៖ កំណត់ nullable=True ដើម្បីឱ្យអាចរក្សាទុក General Preventions (disease_id = NULL)
    disease_id = db.Column(
        db.Integer, 
        db.ForeignKey("tbl_diseases.id", onupdate="CASCADE", ondelete="CASCADE"), 
        nullable=True
    )
    prevention_type = db.Column(db.String(200), nullable=False)
    method = db.Column(db.String(255),nullable=True)
    description = db.Column(db.Text, nullable=True)
    priority = db.Column(db.Integer,default=1,nullable=False)

    #កែសម្រួលទី២៖ កំណត់ nullable=True ក្រែងលោវិធីសាស្ត្រខ្លះគ្មានរូបភាព
    image = db.Column(db.String(255), nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    disease = db.relationship('DiseaseTable', back_populates='preventions')
    def __repr__(self) -> str:
        return f"<Prevention {self.method or self.id}>"