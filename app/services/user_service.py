from typing import Optional

from app.models.user import UserTable
from app.models.role import RoleTable
from extensions import db
from sqlalchemy import or_
from app.services.audit_service import log_audit 


class UserService:
    # ---------- READ ---------- #
    @staticmethod
    def get_stats():
        total = UserTable.query.count()
        active = UserTable.query.filter(UserTable.is_active.is_(True)).count()
        return {
            "total": total,
            "active": active,
            "inactive": total - active,
            "roles": UserTable.query.filter(UserTable.role_id.isnot(None)).count(),
        }

    @staticmethod
    def get_role_names():
        return [r.name for r in RoleTable.query.order_by(RoleTable.name)]
    
    @staticmethod
    def get_user_all(page=1, per_page=10, q="", role="", status=""):
        query = UserTable.query

        if q:
            like = f"%{q}%"
            query = query.filter(or_(
                UserTable.username.ilike(like),
                UserTable.full_name.ilike(like),
                UserTable.email.ilike(like),
            ))

        if role:
            query = query.filter(UserTable.role.has(RoleTable.name == role))

        if status == "active":
            query = query.filter(UserTable.is_active.is_(True))
        elif status == "inactive":
            query = query.filter(UserTable.is_active.is_(False))

        return query.order_by(UserTable.id.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
    
    @staticmethod
    def get_user_by_id(user_id: int) -> Optional[UserTable]:
        return UserTable.query.get(user_id)

    # ---------- CREATE ---------- #

    @staticmethod
    def create_user(data: dict, password: str, role_id: int) -> UserTable:
        role = db.session.get(RoleTable, role_id)
        if role is None:
            raise ValueError("A valid role is required to create a user.")

        user = UserTable(
            username=data["username"],
            email=data["email"],
            full_name=data["full_name"],
            is_active=data.get("is_active", True),
            role=role,
        )
        user.set_password(password)

        try:
            db.session.add(user)
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            raise ValueError(f"Database error: {str(e)}")

        # Audit log
        log_audit(
            "CREATE",
            "users",
            user.id,
            before_data=None,
            after_data={
                "username": user.username,
                "email": user.email,
                "full_name": user.full_name,
                "is_active": user.is_active,
                "roles": [user.role.name]
            }
        )
        return user

    #Create Account with Google OAuth2
    @staticmethod
    def create_google_user(data: dict, google_id: str, role_id: int) -> UserTable:
        role = db.session.get(RoleTable, role_id)
        if role is None:
            raise ValueError("The default user role does not exist.")

        user = UserTable(
            username=data["username"],
            email=data["email"],
            full_name=data["full_name"],
            image=data.get("image"),
            is_active=True,
            email_verified=True,
            google_id=google_id,
            auth_provider="google",
            role=role,
        )

        try:
            db.session.add(user)
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            raise ValueError(f"Database error while creating Google user: {str(e)}") from e

        log_audit(
            "CREATE",
            "users",
            user.id,
            before_data=None,
            after_data={
                "username": user.username,
                "email": user.email,
                "full_name": user.full_name,
                "is_active": user.is_active,
                "auth_provider": user.auth_provider,
                "roles": [user.role.name],
            },
        )
        return user
    # ---------- UPDATE ---------- #
    @staticmethod
    def update_user(
        user: UserTable,
        data: dict,
        password: Optional[str] = None,
        role_id: Optional[int] = None
    ) -> UserTable:

        # Before snapshot
        before_data = {
            "username": user.username,
            "email": user.email,
            "full_name": user.full_name,
            "is_active": user.is_active,
            "roles": [user.role.name] if user.role else []
        }

        user.username = data.get("username", user.username)
        user.email = data.get("email", user.email)
        user.full_name = data.get("full_name", user.full_name)
        user.is_active = data.get("is_active", user.is_active)

        if password:
            user.set_password(password)

        # Update role
        if role_id is not None:
            role = db.session.get(RoleTable, role_id)
            if role is None:
                raise ValueError("A valid role is required to update a user.")
            user.role = role

        try:
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            raise ValueError(f"Database error: {str(e)}")

        # After snapshot
        after_data = {
            "username": user.username,
            "email": user.email,
            "full_name": user.full_name,
            "is_active": user.is_active,
            "roles": [user.role.name] if user.role else []
        }

        # Audit log
        log_audit("UPDATE", "users", user.id, before_data, after_data)

        return user

    # ---------- DELETE ---------- #

    @staticmethod
    def delete_user(user: UserTable) -> None:
        # Before snapshot
        before_data = {
            "username": user.username,
            "email": user.email,
            "full_name": user.full_name,
            "is_active": user.is_active,
            "roles": [user.role.name] if user.role else []
        }

        try:
            db.session.delete(user)
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            raise ValueError(f"Database error: {str(e)}")

        # Audit log
        log_audit("DELETE", "users", user.id, before_data, after_data=None)
