from datetime import datetime,timedelta
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from extensions import db


class UserTable(UserMixin, db.Model):
    __tablename__ = "tbl_users"
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    #ត្រូវមាន role_id ទីនេះ
    role_id = db.Column(db.Integer, db.ForeignKey("tbl_roles.id"), nullable=False)

    full_name = db.Column(db.String(80), nullable=False)
    image = db.Column(db.String(255),nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    email_verified = db.Column(db.Boolean, default=False, nullable=False)
    #NEW: store only the hash, never plain text
    password_hash = db.Column(db.String(255), nullable=True)
    # Unique Google account identifier (Google sub claim)
    google_id = db.Column(db.String(255),unique=True,nullable=True)
    # Authentication provider: local or google
    auth_provider = db.Column(db.String(20),default="local",nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # Note: match RoleTable.users
    reset_code = db.Column(db.String(6), nullable=True)
    reset_code_expire = db.Column(db.DateTime)

    role = db.relationship("RoleTable", back_populates="users")
    farms = db.relationship("FarmTable",back_populates="user",cascade="all, delete-orphan")
    
    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)
        
    def check_password(self, password: str) -> bool:
        return bool(self.password_hash) and check_password_hash(self.password_hash, password)

    # ------------------- GOOGLE AUTHENTICATION -------------------
    def set_google_account(self, google_id: str) -> None:
        self.google_id = google_id

    def is_google_user(self) -> bool:
        return self.google_id is not None

    
    def set_reset_code(self, otp, minutes=5):
        self.reset_code = otp
        self.reset_code_expire = datetime.utcnow() + timedelta(minutes= minutes)

    def is_reset_code_valid(self, otp, minutes = 5):
        return(
            self.reset_code == otp
            and self.reset_code_expire
            and self.reset_code_expire >= datetime.utcnow()
        )
    
    #  # ------------------- EMAIL VERIFICATION -------------------
    # def mark_email_verified(self) -> None:
    #     """Mark user as verified and active."""
    #     self.email_verified = True
    #     self.is_active = True
    #     self.reset_code = None
    #     self.reset_code_expire = None
    
    def has_role(self, role_name: str) -> bool:
        return self.role is not None and self.role.name == role_name

    def get_permission_code(self) -> set[str]:
        if self.role is None:
            return set()
        return {permission.code for permission in self.role.permissions}
    
    def has_permission(self, permission_code: str) -> bool:
        return permission_code in self.get_permission_code()
    
    def __repr__(self) -> str:
        return f"<User {self.username}>"
    