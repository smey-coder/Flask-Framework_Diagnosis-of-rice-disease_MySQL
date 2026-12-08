import os
import uuid
from typing import Optional, List, Union
from werkzeug.utils import secure_filename
from flask import current_app
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import or_

from extensions import db
from app.models.symptoms import SymptomsTable
from app.models.UserNotification import UserNotification
from app.models.user import UserTable
from app.services.audit_service import log_audit

import cloudinary
import cloudinary.uploader
import cloudinary.api

# ================= CONFIG ================= #
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
UPLOAD_FOLDER = "static/images/symptoms"
CLOUDINARY_FOLDER = "symptoms"


# ================= HELPERS ================= #

def allowed_file(filename: str) -> bool:
    """Check if the uploaded file has an allowed extension."""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def save_image(image_file) -> str:
    """
    Save image: 
    - Saves locally to UPLOAD_FOLDER if running on Local (Development).
    - Uploads to Cloudinary if running on Hosting (Production).
    """
    if not image_file:
        return None

    # ពិនិត្យមើលថាតើកំពុងរត់លើ Hosting (Production) ឬ Local
    # ឧ. Render ប្រើប្រាស់ os.environ.get('RENDER') ឬ FLASK_ENV == 'production'
    is_production = os.environ.get("RENDER") or os.environ.get("FLASK_ENV") == "production"

    if is_production:
        # ==========================================
        # PRODUCTION: Upload to Cloudinary
        # ==========================================
        try:
            upload_result = cloudinary.uploader.upload(
                image_file,
                folder=CLOUDINARY_FOLDER,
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
            original_filename = secure_filename(image_file.filename)
            unique_filename = f"{uuid.uuid4().hex}_{original_filename}"

            # កំណត់ទីតាំងថតរក្សាទុកក្នុង Project
            save_path = os.path.join(current_app.root_path, UPLOAD_FOLDER)
            os.makedirs(save_path, exist_ok=True)
            
            file_path = os.path.join(save_path, unique_filename)
            image_file.save(file_path)
            
            # Return filename to save in the database
            return unique_filename
        except Exception as e:
            current_app.logger.error(f"Local image save failed: {e}")
            return None


def delete_image(image_url_or_filename: str):
    """
    Delete image:
    - Deletes from Cloudinary if it's a Cloudinary URL.
    - Deletes from local UPLOAD_FOLDER if it's a local filename.
    """
    if not image_url_or_filename:
        return

    is_production = os.environ.get("RENDER") or os.environ.get("FLASK_ENV") == "production"

    try:
        # ពិនិត្យមើលថាតើជារូបភាពនៅលើ Cloudinary ឬអត់
        if "cloudinary.com" in image_url_or_filename:
            # ទាញយក public_id ឱ្យបានត្រឹមត្រូវពី URL
            path_parts = image_url_or_filename.split("/upload/")
            if len(path_parts) > 1:
                file_subpath = path_parts[1]
                if file_subpath.startswith("v"):
                    file_subpath = "/".join(file_subpath.split("/")[1:])
                
                # ដក Extension ចេញដើម្បីបាន public_id (ឧ. symptoms/uuid_filename)
                public_id = os.path.splitext(file_subpath)[0]
                cloudinary.uploader.destroy(public_id)
        else:
            # បើមិនមែនជា URL របស់ Cloudinary គឺលុបចេញពី Folder Local ក្នុងเครื่อง
            filename = os.path.basename(image_url_or_filename)
            file_path = os.path.join(current_app.root_path, UPLOAD_FOLDER, filename)
            
            if os.path.exists(file_path):
                os.remove(file_path)

    except Exception as e:
        current_app.logger.error(f"Image deletion failed: {e}")
# ================= SERVICE ================= #

class SymptomService:
    """Service layer for symptom-related operations matching DiseaseService architecture"""

    # ---------- READ ---------- #

    @staticmethod
    def get_symptom_all(page=1, per_page=10):
        """Get all symptoms with pagination"""
        return SymptomsTable.query.order_by(SymptomsTable.id.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )

    @staticmethod
    def get_symptom_by_id(symptom_id: int) -> Optional[SymptomsTable]:
        """Retrieve a symptom by ID"""
        return SymptomsTable.query.get(symptom_id)

    @staticmethod
    def search_symptoms(symptom_name=None, symptom_group=None, is_active=None, page=1, per_page=10):
        """Search symptoms by filters with pagination"""
        query = SymptomsTable.query

        if symptom_name:
            like = f"%{symptom_name}%"
            query = query.filter(or_(
                SymptomsTable.name_kh.ilike(like),
                SymptomsTable.name_eng.ilike(like),
            ))
        if symptom_group:
            query = query.filter(SymptomsTable.symptom_group == symptom_group)

        # Status filter
        if is_active is not None and is_active != "":
            if is_active in ("1", True, 1, "true", "True"):
                query = query.filter(SymptomsTable.is_active.is_(True))
            elif is_active in ("0", False, 0, "false", "False"):
                query = query.filter(SymptomsTable.is_active.is_(False))

        query = query.order_by(SymptomsTable.id.desc())
        return query.paginate(page=page, per_page=per_page, error_out=False)

    # ---------- CREATE ---------- #

    @staticmethod
    def create_symptom(
        data: Optional[dict] = None,
        symptom_name: Optional[str] = None,
        symptom_group: Optional[str] = None,
        description: Optional[str] = "",
        is_active: bool = True,
        image_file=None,
        name_kh: Optional[str] = None,
        name_eng: Optional[str] = None,
    ) -> SymptomsTable:
        """Create a new symptom with flexible parameter input (dict or kwargs)."""
        if data and isinstance(data, dict):
            name_kh = data.get("name_kh", data.get("symptom_name", name_kh or symptom_name))
            name_eng = data.get("name_eng", name_eng)
            symptom_group = data.get("symptom_group", symptom_group)
            description = data.get("description", description)
            is_active = data.get("is_active", is_active)

        name_kh = name_kh or symptom_name
        if not name_kh or not name_kh.strip():
            raise ValueError("Khmer symptom name is required.")

        name_kh = name_kh.strip()
        name_eng = (name_eng or "").strip() or None
        filename = ""

        try:
            if SymptomsTable.query.filter_by(name_kh=name_kh).first():
                raise ValueError("This Khmer symptom name already exists.")
            if name_eng and SymptomsTable.query.filter_by(name_eng=name_eng).first():
                raise ValueError("This English symptom name already exists.")

            # 2. Upload image if provided
            if image_file and hasattr(image_file, "filename") and image_file.filename:
                if not allowed_file(image_file.filename):
                    raise ValueError(f"Invalid image format. Allowed: {', '.join(ALLOWED_EXTENSIONS)}")
                filename = save_image(image_file)

            # 3. Instantiate model
            symptom = SymptomsTable(
                name_kh=name_kh,
                name_eng=name_eng,
                symptom_group=symptom_group,
                description=description or "",
                image=filename,
                is_active=is_active if is_active is not None else True,
            )

            db.session.add(symptom)
            db.session.flush()

            for user in UserTable.query.all():
                db.session.add(
                    UserNotification(
                        user_id=user.id,
                        symptom_id=symptom.id,
                        category="symptom",
                        is_read=False,
                        is_deleted=False,
                    )
                )
            db.session.commit()
            # 4. Audit log
            log_audit(
                "CREATE",
                "symptoms",
                symptom.id,
                before_data=None,
                after_data={
                    "name_kh": symptom.name_kh,
                    "name_eng": symptom.name_eng,
                    "symptom_group": symptom.symptom_group,
                    "description": symptom.description,
                    "image": symptom.image,
                    "is_active": symptom.is_active,
                },
            )
            return symptom
        except SQLAlchemyError as e:
            db.session.rollback()
            if filename:
                delete_image(filename)
            raise ValueError(f"Database error: {str(e)}")

        except Exception as e:
            db.session.rollback()
            if filename:
                delete_image(filename)
            raise e
    # ---------- UPDATE ---------- #
    @staticmethod
    def update_symptom(
        symptom_id: int, data: dict, image_file=None
    ) -> Optional[SymptomsTable]:
        """Update an existing symptom with optional image upload and audit logging"""
        symptom = SymptomsTable.query.get(symptom_id)
        if not symptom:
            raise ValueError("Symptom not found.")

        # Snapshot before update
        before_data = {
            "name_kh": symptom.name_kh,
            "name_eng": symptom.name_eng,
            "symptom_group": symptom.symptom_group,
            "description": symptom.description,
            "image": symptom.image,
            "is_active": symptom.is_active,
        }

        old_image = symptom.image
        new_filename = None

        # Process new image upload if present
        if image_file and hasattr(image_file, "filename") and image_file.filename:
            if not allowed_file(image_file.filename):
                raise ValueError(f"Invalid image format. Allowed: {', '.join(ALLOWED_EXTENSIONS)}")
            new_filename = save_image(image_file)
            symptom.image = new_filename

        # Update text fields
        new_name = data.get("name_kh", data.get("symptom_name", symptom.name_kh))
        if new_name:
            new_name = new_name.strip()
        else:
            raise ValueError("Khmer symptom name is required.")
        new_eng = data.get("name_eng", symptom.name_eng)
        new_eng = (new_eng or "").strip() or None

        # Duplicate check if name changed
        duplicate = SymptomsTable.query.filter(
            SymptomsTable.id != symptom.id,
            SymptomsTable.name_kh == new_name,
        ).first()

        if duplicate:
            if new_filename:
                delete_image(new_filename)
            raise ValueError("Another symptom with this Khmer name already exists.")

        if new_eng:
            duplicate_english_name = SymptomsTable.query.filter(
                SymptomsTable.id != symptom.id,
                SymptomsTable.name_eng == new_eng,
            ).first()
            if duplicate_english_name:
                if new_filename:
                    delete_image(new_filename)
                raise ValueError("Another symptom with this English name already exists.")

        symptom.name_kh = new_name
        symptom.name_eng = new_eng
        symptom.symptom_group = data.get("symptom_group", symptom.symptom_group)
        symptom.description = data.get("description", symptom.description)
        symptom.is_active = data.get("is_active", symptom.is_active)

        try:
            db.session.commit()

            # Delete old image only after successful DB commit
            if new_filename and old_image:
                delete_image(old_image)

        except SQLAlchemyError as e:
            db.session.rollback()
            if new_filename:
                delete_image(new_filename)
            raise ValueError(f"Database error: {str(e)}")

        # Snapshot after update
        after_data = {
            "name_kh": symptom.name_kh,
            "name_eng": symptom.name_eng,
            "symptom_group": symptom.symptom_group,
            "description": symptom.description,
            "image": symptom.image,
            "is_active": symptom.is_active,
        }

        # Audit log
        log_audit("UPDATE", "symptoms", symptom.id, before_data, after_data)

        return symptom

    # ---------- DELETE ---------- #

    @staticmethod
    def delete_symptom(symptom_id: int) -> bool:
        """Delete a symptom with relational constraint handling and file cleanup"""
        symptom = SymptomsTable.query.get(symptom_id)
        if not symptom:
            raise ValueError("Symptom not found.")
        before_data = {
            "name_kh": symptom.name_kh,
            "name_eng": symptom.name_eng,
            "symptom_group": symptom.symptom_group,
            "description": symptom.description,
            "image": symptom.image,
            "is_active": symptom.is_active,
        }
        image_filename = symptom.image
        try:
            #Remove related UserNotification entries before deleting the symptom
            UserNotification.query.filter_by(symptom_id=symptom.id).update(
                {UserNotification.symptom_id: None},
                synchronize_session=False,
            )
            db.session.delete(symptom)
            db.session.commit()

        except SQLAlchemyError as e:
            db.session.rollback()

            if "foreign key constraint" in str(e).lower():
                raise ValueError(
                    "Cannot delete this symptom because it is linked to rules or diseases."
                )

            raise ValueError(f"Database error: {str(e)}")

        # Delete image from static storage after DB removal succeeds
        if image_filename:
            delete_image(image_filename)

        # Audit log
        log_audit("DELETE", "symptoms", symptom_id, before_data, after_data=None)

        return True

    # ---------- FILTERS ---------- #

    @staticmethod
    def get_active_symptoms() -> List[SymptomsTable]:
        """Get list of active symptoms for dropdowns or expert rules"""
        return SymptomsTable.query.filter_by(is_active=True).all()

    @staticmethod
    def get_symptoms_by_group(symptom_group: str) -> List[SymptomsTable]:
        """Filter symptoms by group (e.g., Leaf, Stem, Grain)"""
        return SymptomsTable.query.filter_by(symptom_group=symptom_group).all()