import re
from extensions import db
from app.models.chatbot import ChatbotTable


class ChatbotService:
    INTENT_REGEX = re.compile(r"^[a-zA-Z0-9_-]{1,50}$")

    @staticmethod
    def is_valid_intent_key(raw: str) -> bool:
        val = (raw or "").strip()
        return bool(ChatbotService.INTENT_REGEX.match(val))

    @staticmethod
    def clean_intent_key(raw: str) -> str:
        return (raw or "").strip().lower()

    @staticmethod
    def clean_icon(raw: str) -> str:
        icon = (raw or "").strip()
        if not re.match(r"^bi-[a-z0-9-]+$", icon):
            return "bi-chat-dots-fill"
        return icon

    @staticmethod
    def get_active_for_api(lang: str = "en") -> list[dict]:
        lang = "km" if lang == "km" else "en"
        rows = (
            ChatbotTable.query
            .filter_by(is_active=True)
            .order_by(ChatbotTable.display_order.asc(), ChatbotTable.id.asc())
            .all()
        )
        return [r.to_chat_dict(lang=lang) for r in rows]

    @staticmethod
    def list_items(q: str = "", status: str = "") -> list[ChatbotTable]:
        query = ChatbotTable.query
        if q:
            like = f"%{q}%"
            query = query.filter(
                db.or_(
                    ChatbotTable.intent_key.ilike(like),
                    ChatbotTable.title_kh.ilike(like),
                    ChatbotTable.title_en.ilike(like),
                    ChatbotTable.keywords_kh.ilike(like),
                    ChatbotTable.keywords_en.ilike(like),
                )
            )
        if status == "active":
            query = query.filter_by(is_active=True)
        elif status == "inactive":
            query = query.filter_by(is_active=False)

        return query.order_by(ChatbotTable.display_order.asc(), ChatbotTable.id.asc()).all()

    @staticmethod
    def get_stats() -> dict:
        return {
            "total_count": ChatbotTable.query.count(),
            "active_count": ChatbotTable.query.filter_by(is_active=True).count(),
            "quick_count": ChatbotTable.query.filter_by(is_active=True, show_in_quick=True).count(),
        }

    @staticmethod
    def get_by_id(item_id: int) -> ChatbotTable:
        return ChatbotTable.query.get_or_404(item_id)

    @staticmethod
    def find_duplicate(field: str, value: str, exclude_id: int | None = None) -> ChatbotTable | None:
        val = (value or "").strip()
        if not val:
            return None

        allowed_fields = {
            "intent_key": ChatbotTable.intent_key,
            "title_kh": ChatbotTable.title_kh,
            "title_en": ChatbotTable.title_en,
            "quick_label_kh": ChatbotTable.quick_label_kh,
            "quick_label_en": ChatbotTable.quick_label_en,
        }
        col = allowed_fields.get(field)
        if col is None:
            return None

        if field == "intent_key":
            val = val.lower()

        query = ChatbotTable.query.filter(db.func.lower(db.func.trim(col)) == val.lower())
        if exclude_id is not None:
            query = query.filter(ChatbotTable.id != exclude_id)
        return query.first()

    @staticmethod
    def validate_form_duplicates(form, exclude_id: int | None = None) -> dict[str, str]:
        errors = {}
        raw_intent = (form.intent_key.data or "").strip()

        if not ChatbotService.is_valid_intent_key(raw_intent):
            errors["intent_key"] = "សូមវាយតែអក្សរអង់គ្លេស លេខ ឬសញ្ញា _ / - ប៉ុណ្ណោះ (ហាមអក្សរខ្មែរ ឬដកឃ្លា)។"
        else:
            dup = ChatbotService.find_duplicate("intent_key", raw_intent, exclude_id)
            if dup:
                errors["intent_key"] = f"កូដ Intent '{raw_intent}' មានក្នុងប្រព័ន្ធរួចហើយ!"

        checks = [
            ("title_kh", form.title_kh.data, "ចំណងជើងខ្មែរនេះមានក្នុងប្រព័ន្ធរួចហើយ"),
            ("title_en", form.title_en.data, "ចំណងជើងអង់គ្លេសនេះមានក្នុងប្រព័ន្ធរួចហើយ"),
            ("quick_label_kh", form.quick_label_kh.data, "ឈ្មោះប៊ូតុងស្រាប់ (ខ្មែរ) នេះមានរួចហើយ"),
            ("quick_label_en", form.quick_label_en.data, "ឈ្មោះប៊ូតុងស្រាប់ (English) នេះមានរួចហើយ"),
        ]
        for field_name, val, msg in checks:
            dup = ChatbotService.find_duplicate(field_name, val, exclude_id)
            if dup:
                errors[field_name] = f"{msg} (Intent: {dup.intent_key})!"

        return errors

    @staticmethod
    def _apply_form(item: ChatbotTable, form) -> None:
        item.intent_key = ChatbotService.clean_intent_key(form.intent_key.data)
        item.icon = ChatbotService.clean_icon(form.icon.data)
        item.display_order = form.display_order.data if form.display_order.data is not None else 0
        item.show_in_quick = bool(form.show_in_quick.data)
        item.is_active = bool(form.is_active.data)

        item.title_kh = (form.title_kh.data or "").strip()
        item.quick_label_kh = (form.quick_label_kh.data or "").strip()
        item.keywords_kh = (form.keywords_kh.data or "").strip()
        item.intro_kh = (form.intro_kh.data or "").strip()
        item.steps_kh = (form.steps_kh.data or "").strip()
        item.note_kh = (form.note_kh.data or "").strip()

        item.title_en = (form.title_en.data or "").strip()
        item.quick_label_en = (form.quick_label_en.data or "").strip()
        item.keywords_en = (form.keywords_en.data or "").strip()
        item.intro_en = (form.intro_en.data or "").strip()
        item.steps_en = (form.steps_en.data or "").strip()
        item.note_en = (form.note_en.data or "").strip()

    @staticmethod
    def create_from_form(form) -> ChatbotTable:
        item = ChatbotTable()
        ChatbotService._apply_form(item, form)
        db.session.add(item)
        db.session.commit()
        return item

    @staticmethod
    def update_from_form(item: ChatbotTable, form) -> ChatbotTable:
        ChatbotService._apply_form(item, form)
        db.session.commit()
        return item

    @staticmethod
    def toggle_status(item: ChatbotTable) -> ChatbotTable:
        item.is_active = not item.is_active
        db.session.commit()
        return item

    @staticmethod
    def delete_item(item: ChatbotTable) -> None:
        db.session.delete(item)
        db.session.commit()