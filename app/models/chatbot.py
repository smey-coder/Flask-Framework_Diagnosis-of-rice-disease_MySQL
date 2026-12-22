from datetime import datetime
from extensions import db


class ChatbotTable(db.Model):
    __tablename__ = "tbl_chatbot"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    intent_key = db.Column(db.String(50), unique=True, nullable=False)
    icon = db.Column(db.String(60), nullable=False, default="bi-chat-dots-fill")

    keywords_kh = db.Column(db.Text, nullable=False, default="")
    keywords_en = db.Column(db.Text, nullable=False, default="")

    quick_label_kh = db.Column(db.String(100), nullable=True)
    quick_label_en = db.Column(db.String(100), nullable=True)

    title_kh = db.Column(db.String(255), nullable=False)
    title_en = db.Column(db.String(255), nullable=False)

    intro_kh = db.Column(db.Text, nullable=True)
    intro_en = db.Column(db.Text, nullable=True)

    steps_kh = db.Column(db.Text, nullable=True)
    steps_en = db.Column(db.Text, nullable=True)

    note_kh = db.Column(db.Text, nullable=True)
    note_en = db.Column(db.Text, nullable=True)

    show_in_quick = db.Column(db.Boolean, nullable=False, default=True)
    display_order = db.Column(db.Integer, nullable=False, default=0)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    def to_chat_dict(self, lang: str = "km") -> dict:
        is_km = (lang == "km")
        kw_kh = [k.strip() for k in (self.keywords_kh or "").split(",") if k.strip()]
        kw_en = [k.strip() for k in (self.keywords_en or "").split(",") if k.strip()]
        all_keywords = list(dict.fromkeys(kw_kh + kw_en))

        raw_steps = self.steps_kh if is_km else (self.steps_en or self.steps_kh)
        steps = [line.strip() for line in (raw_steps or "").splitlines() if line.strip()]

        return {
            "id": self.id,
            "intent_key": self.intent_key,
            "icon": self.icon or "bi-chat-dots-fill",
            "keywords": all_keywords,
            "quick_label": (
                (self.quick_label_kh or self.title_kh)
                if is_km
                else (self.quick_label_en or self.title_en)
            ),
            "title": self.title_kh if is_km else (self.title_en or self.title_kh),
            "intro": (
                (self.intro_kh or "")
                if is_km
                else (self.intro_en or self.intro_kh or "")
            ),
            "steps": steps,
            "note": (
                (self.note_kh or "")
                if is_km
                else (self.note_en or self.note_kh or "")
            ),
            "show_in_quick": bool(self.show_in_quick),
            "display_order": int(self.display_order or 0),
        }

    def to_admin_dict(self) -> dict:
        return {
            "id": self.id,
            "intent_key": self.intent_key,
            "icon": self.icon or "bi-chat-dots-fill",
            "keywords_kh": self.keywords_kh or "",
            "keywords_en": self.keywords_en or "",
            "quick_label_kh": self.quick_label_kh or "",
            "quick_label_en": self.quick_label_en or "",
            "title_kh": self.title_kh or "",
            "title_en": self.title_en or "",
            "intro_kh": self.intro_kh or "",
            "intro_en": self.intro_en or "",
            "steps_kh": self.steps_kh or "",
            "steps_en": self.steps_en or "",
            "note_kh": self.note_kh or "",
            "note_en": self.note_en or "",
            "display_order": int(self.display_order or 0),
            "show_in_quick": bool(self.show_in_quick),
            "is_active": bool(self.is_active),
        }