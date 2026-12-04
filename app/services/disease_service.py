from typing import Optional, List

import cloudinary
from app.models.UserNotification import UserNotification
from app.models.user import UserTable
from extensions import db
from app.models.diseases import DiseaseTable
from sqlalchemy.exc import SQLAlchemyError
from flask import current_app
from werkzeug.utils import secure_filename
import os
import cloudinary.uploader
import cloudinary.api
from sqlalchemy import or_

from app.services.audit_service import log_audit

# ================= CONFIG ================= #
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif"}
UPLOAD_FOLDER = "static/images/diseases"
CLOUDINARY_FOLDER = "diseases"

def allowed_file(filename: str) -> bool:
    """Check if the uploaded file has an allowed extension."""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in current_app.config.get('ALLOWED_EXTENSIONS', {'png', 'jpg', 'jpeg', 'webp'})


def save_image(image_file) -> str:
    """Save image: Local folder if in development, Cloudinary if in production."""
    if not image_file:
        return None

    # ពិនិត្យមើលថាតើកំពុងរត់លើ Production (Hosting) ឬ Local
    # ឧទាហរណ៍៖ យើងអាចពិនិត្យតាម os.environ.get('RENDER') ឬ FLASK_ENV == 'production'
    is_production = os.environ.get('RENDER') or os.environ.get('FLASK_ENV') == 'production'

    if is_production:
        # ==========================================
        # PRODUCTION: Upload to Cloudinary
        # ==========================================
        try:
            upload_result = cloudinary.uploader.upload(
                image_file,
                folder=current_app.config.get('CLOUDINARY_FOLDER', 'diseases'),
                resource_type="image"
            )
            return upload_result.get("secure_url")
        except Exception as e:
            current_app.logger.error(f"Cloudinary upload failed: {e}")
            return None
    else:
        # ==========================================
        # LOCAL DEVELOPMENT: Save to Project Folder
        # ==========================================
        try:
            filename = secure_filename(image_file.filename)
            # បន្ថែម Timestamp ខាងមុខដើម្បីការពារការជាន់ឈ្មោះ
            import time
            filename = f"{int(time.time())}_{filename}"
            
            upload_folder = current_app.config.get('UPLOAD_FOLDER', 'app/static/images/diseases')
            save_path = os.path.join(current_app.root_path, '..', upload_folder) if not os.path.isabs(upload_folder) else upload_folder
            
            os.makedirs(save_path, exist_ok=True)
            file_path = os.path.join(save_path, filename)
            image_file.save(file_path)
            
            # Return relative path to save in DB (e.g., 'diseases/filename.jpg')
            return filename
        except Exception as e:
            current_app.logger.error(f"Local image save failed: {e}")
            return None


def delete_image(image_path_or_url: str):
    """Delete image: Local file if local path, Cloudinary if URL."""
    if not image_path_or_url:
        return

    is_production = os.environ.get('RENDER') or os.environ.get('FLASK_ENV') == 'production'

    try:
        # បើជា URL របស់ Cloudinary
        if "cloudinary.com" in image_path_or_url:
            # ទាញយក public_id ឱ្យបានត្រឹមត្រូវពី Cloudinary URL
            # ឧទាហរណ៍ URL: https://res.cloudinary.com/.../image/upload/v123456/diseases/sample_abc.jpg
            path_parts = image_path_or_url.split("/upload/")
            if len(path_parts) > 1:
                # យកផ្នែកខាងក្រោយ upload/ (មិនរាប់បញ្ចូល version v123456 ប្រសិនបើមាន)
                file_subpath = path_parts[1]
                if file_subpath.startswith("v"):
                    file_subpath = "/".join(file_subpath.split("/")[1:])
                
                # ដក Extension ចេញ (ឧ. .jpg)
                public_id = os.path.splitext(file_subpath)[0]
                cloudinary.uploader.destroy(public_id)
        
        else:
            # បើជា Local File Path (រក្សាទុកក្នុង upload_folder)
            upload_folder = current_app.config.get('UPLOAD_FOLDER', 'app/static/images/diseases')
            # បើ image_path_or_url គ្រាន់តែជា filename ធម្មតា
            filename = os.path.basename(image_path_or_url)
            file_path = os.path.join(current_app.root_path, '..', upload_folder, filename)
            
            if os.path.exists(file_path):
                os.remove(file_path)

    except Exception as e:
        current_app.logger.error(f"Image deletion failed: {e}")

# ================= SERVICE ================= #
class DiseaseService:

    # ---------- READ ---------- #

    @staticmethod
    def get_disease_all(page=1, per_page=10):
        """Get all diseases with pagination"""
        return DiseaseTable.query.order_by(DiseaseTable.id.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )

    @staticmethod
    def get_disease_by_id(disease_id: int) -> Optional[DiseaseTable]:
        return DiseaseTable.query.get(disease_id)

    @staticmethod
    def search_diseases(disease_name=None, disease_type=None, severity_level=None, is_active=None,page=1, per_page=10):
        """Search diseases by filters with pagination"""
        query = DiseaseTable.query
        if disease_name:
            like = f"%{disease_name}%"
            query = query.filter(or_(
                DiseaseTable.name_kh.ilike(like),
                DiseaseTable.name_eng.ilike(like),
            ))
        if disease_type:
            query = query.filter(DiseaseTable.disease_type == disease_type)
        if severity_level:
            query = query.filter(DiseaseTable.severity_level == severity_level)

        # Status
        if is_active is not None:

            if is_active == "1":
                query = query.filter(
                    DiseaseTable.is_active.is_(True)
                )

            elif is_active == "0":
                query = query.filter(
                    DiseaseTable.is_active.is_(False)
                )
        query = query.order_by(DiseaseTable.id.desc())
        return query.paginate(page=page, per_page=per_page, error_out=False)

    @staticmethod
    def get_active_disease_by_id(disease_id: int) -> Optional[DiseaseTable]:
        """Public page: only diseases that are switched on."""
        return DiseaseTable.query.filter(
            DiseaseTable.id == disease_id,
            DiseaseTable.is_active.is_(True),
        ).first()

    @staticmethod
    def get_other_diseases(disease_id: int, limit: int = 3):
        """Sidebar list on the detail page."""
        return (
            DiseaseTable.query
            .filter(
                DiseaseTable.id != disease_id,
                DiseaseTable.is_active.is_(True),
            )
            .order_by(DiseaseTable.id)
            .limit(limit)
            .all()
        )
    @staticmethod
    def search_public_diseases(q="", disease_type="", severity="", page=1, per_page=9):
        query = DiseaseTable.query.filter(DiseaseTable.is_active.is_(True))

        if q:
            like = f"%{q}%"
            query = query.filter(or_(
                DiseaseTable.name_kh.ilike(like),
                DiseaseTable.name_eng.ilike(like),
                DiseaseTable.description.ilike(like),
            ))
        if disease_type:
            query = query.filter(DiseaseTable.disease_type == disease_type)
        if severity:
            query = query.filter(DiseaseTable.severity_level == severity)

        return query.order_by(DiseaseTable.id).paginate(
            page=page, per_page=per_page, error_out=False
        )

    @staticmethod
    def get_disease_types():
        rows = (db.session.query(DiseaseTable.disease_type)
                .filter(DiseaseTable.is_active.is_(True), DiseaseTable.disease_type.isnot(None))
                .distinct().order_by(DiseaseTable.disease_type).all())
        return [r[0] for r in rows]

    @staticmethod
    def get_severity_levels():
        rows = (db.session.query(DiseaseTable.severity_level)
                .filter(DiseaseTable.is_active.is_(True), DiseaseTable.severity_level.isnot(None))
                .distinct().order_by(DiseaseTable.severity_level).all())
        return [r[0] for r in rows]
    
    # ---------- CREATE ---------- #
    @staticmethod
    def create_disease(data: dict, image_file=None) -> DiseaseTable:
        """Create a new disease with optional image upload"""
        name_kh = data.get("name_kh", data.get("disease_name"))
        name_kh = name_kh.strip() if name_kh else ""
        name_eng = (data.get("name_eng", data.get("disease_name_eng")) or "").strip() or None
        if not name_kh:
            raise ValueError("A Khmer disease name is required.")
        if DiseaseTable.query.filter_by(name_kh=name_kh).first():
            raise ValueError("This Khmer disease name already exists.")
        if name_eng and DiseaseTable.query.filter_by(name_eng=name_eng).first():
            raise ValueError("This English disease name already exists.")
        filename = ""
        try:
            # ==========================================
            # 1. Upload image
            # ==========================================
            if image_file:
                if not allowed_file(image_file.filename):
                    raise ValueError(
                        "Invalid image format. Allowed: png, jpg, jpeg, gif"
                    )
                filename = save_image(image_file)

            # ==========================================
            # 2. Create disease
            # ==========================================
            disease = DiseaseTable(
                name_kh=name_kh,
                name_eng=name_eng,
                disease_type=data["disease_type"],
                description=data.get("description", ""),
                severity_level=data.get("severity_level", "Low"),
                image=filename,
                is_active=data.get("is_active", True)
            )

            db.session.add(disease)
            # IMPORTANT:
            # Generate disease.id before creating notification
            db.session.flush()
            print("Disease created:", disease.id)

            # ==========================================
            # 3. Get all users
            # ==========================================
            users = UserTable.query.all()
            print("Total users:", len(users))

            # ==========================================
            # 4. Create notification for ALL users
            # ==========================================
            for user in users:
                notification = UserNotification(
                    user_id=user.id,
                    disease_id=disease.id,
                    monitoring_id=None,
                    category="disease",
                    is_read=False,
                    is_deleted=False
                )

                # IMPORTANT:
                # Add notification INSIDE the loop
                db.session.add(notification)

                print(
                    f"Notification created "
                    f"for user {user.id}, "
                    f"disease {disease.id}"
                )
            # ==========================================
            # 5. Commit disease + notifications
            # ==========================================
            db.session.commit()
            # ==========================================
            # 6. Audit log
            # ==========================================
            log_audit(
                "CREATE",
                "diseases",
                disease.id,
                before_data=None,
                after_data={
                    "name_kh": disease.name_kh,
                    "name_eng": disease.name_eng,
                    "disease_type": disease.disease_type,
                    "description": disease.description,
                    "severity_level": disease.severity_level,
                    "image": disease.image,
                    "is_active": disease.is_active
                }
            )

            return disease

        except SQLAlchemyError as e:
            db.session.rollback()
            if filename:
                delete_image(filename)
            raise ValueError(
                f"Database error: {str(e)}"
            )
        except Exception as e:
            db.session.rollback()
            if filename:
                delete_image(filename)
            raise



    # ---------- UPDATE ---------- #
    @staticmethod
    def update_disease(disease_id: int, data: dict, image_file=None) -> Optional[DiseaseTable]:
        disease = DiseaseTable.query.get(disease_id)
        if not disease:
            return None
        # Snapshot before
        before_data = {
            "name_kh": disease.name_kh,
            "name_eng": disease.name_eng,
            "disease_type": disease.disease_type,
            "description": disease.description,
            "severity_level": disease.severity_level,
            "image": disease.image,
            "is_active": disease.is_active
        }

        name_kh = data.get("name_kh", data.get("disease_name", disease.name_kh))
        name_kh = name_kh.strip() if name_kh else ""
        name_eng = data.get("name_eng", data.get("disease_name_eng", disease.name_eng))
        name_eng = (name_eng or "").strip() or None
        if not name_kh:
            raise ValueError("A Khmer disease name is required.")

        duplicate_name_kh = DiseaseTable.query.filter(
            DiseaseTable.id != disease.id,
            DiseaseTable.name_kh == name_kh,
        ).first()
        if duplicate_name_kh:
            raise ValueError("This Khmer disease name already exists.")
        if name_eng:
            duplicate_name_eng = DiseaseTable.query.filter(
                DiseaseTable.id != disease.id,
                DiseaseTable.name_eng == name_eng,
            ).first()
            if duplicate_name_eng:
                raise ValueError("This English disease name already exists.")

        # Handle image upload
        old_image = disease.image  # store old image name for potential delete
        if image_file and hasattr(image_file, 'filename') and image_file.filename:
            if image_file:
                if not allowed_file(image_file.filename):
                    raise ValueError("Invalid image format. Allowed: png, jpg, jpeg, gif")
                new_filename = save_image(image_file)
                disease.image = new_filename
                if old_image:
                    delete_image(old_image)

        # Update fields
        disease.name_kh = name_kh
        disease.name_eng = name_eng
        disease.disease_type = data.get("disease_type", disease.disease_type)
        disease.description = data.get("description", disease.description)
        disease.severity_level = data.get("severity_level", disease.severity_level)
        disease.is_active = data.get("is_active", disease.is_active)

        try:
            db.session.commit()
        except SQLAlchemyError as e:
            db.session.rollback()
            if image_file:
                delete_image(disease.image)
                disease.image = old_image
            raise ValueError(f"Database error: {str(e)}")

        # Snapshot after
        after_data = {
            "name_kh": disease.name_kh,
            "name_eng": disease.name_eng,
            "disease_type": disease.disease_type,
            "description": disease.description,
            "severity_level": disease.severity_level,
            "image": disease.image,
            "is_active": disease.is_active
        }

        #Audit log
        log_audit("UPDATE", "diseases", disease.id, before_data, after_data)

        return disease

    # ---------- DELETE ---------- #

    @staticmethod
    def delete_disease(disease_id: int) -> bool:
        disease = DiseaseTable.query.get(disease_id)
        if not disease:
            raise ValueError("Disease not found.")
        # Snapshot before delete (for audit)
        before_data = {
            "name_kh": disease.name_kh,
            "name_eng": disease.name_eng,
            "disease_type": disease.disease_type,
            "description": disease.description,
            "severity_level": disease.severity_level,
            "image": disease.image,
            "is_active": disease.is_active
        }

        image_filename = disease.image  # store before delete

        try:
            #Delete from DB
            db.session.delete(disease)
            db.session.commit()
        except SQLAlchemyError as e:
            db.session.rollback()
            #Handle foreign key error (IMPORTANT)
            if "foreign key constraint" in str(e).lower():
                raise ValueError(
                    "Cannot delete this disease because it is linked to other records (symptoms, treatments, etc)."
                )
            raise ValueError(f"Database error: {str(e)}")
        #Delete image AFTER DB success
        if image_filename:
            try:
                delete_image(image_filename)
            except Exception as img_err:
                # don't break system if image delete fails
                print(f"Image delete warning: {img_err}")
        # Audit log
        log_audit("DELETE", "diseases", disease_id, before_data, after_data=None)
        return True
    # ---------- FILTERS ---------- #
    @staticmethod
    def get_active_diseases() -> List[DiseaseTable]:
        return DiseaseTable.query.filter_by(is_active=True).all()
    @staticmethod
    def get_diseases_by_type(disease_type: str) -> List[DiseaseTable]:
        return DiseaseTable.query.filter_by(disease_type=disease_type).all()
    @staticmethod
    def get_diseases_by_severity(severity_level: str) -> List[DiseaseTable]:
        return DiseaseTable.query.filter_by(severity_level=severity_level).all()