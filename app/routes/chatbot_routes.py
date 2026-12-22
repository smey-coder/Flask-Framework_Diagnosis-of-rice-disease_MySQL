from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash, session
from flask_login import login_required, current_user
from extensions import db
from app.forms.chat_bot_form import ChatbotForm
from app.services.chatbot_service import ChatbotService

chatbot_bp = Blueprint("chatbot", __name__)


def _is_admin_user() -> bool:
    if not current_user.is_authenticated:
        return False
    if hasattr(current_user, "has_role"):
        return current_user.has_role("Admin") or current_user.has_role("Expert")
    return True


# ================= PUBLIC API (ទាញដោយ ai_chatbot_widget.html) =================
@chatbot_bp.route("/api/chatbot", methods=["GET"])
def api_get_chatbot():
    lang = request.args.get("lang") or session.get("lang", "en")
    lang = "km" if lang == "km" else "en"
    try:
        items = ChatbotService.get_active_for_api(lang=lang)
        return jsonify({"ok": True, "lang": lang, "items": items}), 200
    except Exception as e:
        print(f"[Chatbot API Error]: {e}")
        return jsonify({"ok": False, "lang": lang, "items": []}), 500


# ================= REAL-TIME DUPLICATE CHECK API (ADMIN) =================
@chatbot_bp.route("/admin/chatbot/check-duplicate", methods=["GET"])
@login_required
def check_duplicate():
    if not _is_admin_user():
        return jsonify({"ok": False, "exists": False}), 403

    field = (request.args.get("field") or "").strip()
    value = (request.args.get("value") or "").strip()
    exclude_id = request.args.get("exclude_id", type=int)

    if not value:
        return jsonify({"ok": True, "exists": False, "invalid": False}), 200

    if field == "intent_key" and not ChatbotService.is_valid_intent_key(value):
        return jsonify({
            "ok": True,
            "exists": False,
            "invalid": True,
            "message": "សូមវាយតែអក្សរអង់គ្លេស លេខ ឬសញ្ញា _ / - ប៉ុណ្ណោះ (ហាមអក្សរខ្មែរ ឬដកឃ្លា)!",
        }), 200

    dup = ChatbotService.find_duplicate(field, value, exclude_id=exclude_id)
    if dup:
        labels = {
            "intent_key": f"កូដ Intent '{value}' មានក្នុងប្រព័ន្ធរួចហើយ! សូមប្រើឈ្មោះផ្សេង។",
            "title_kh": f"ចំណងជើង '{value}' មានរួចហើយ (Intent: {dup.intent_key})! មិនចាំបាច់បញ្ចូលម្ដងទៀតទេ។",
            "title_en": f"Title '{value}' មានរួចហើយ (Intent: {dup.intent_key})! មិនចាំបាច់បញ្ចូលម្ដងទៀតទេ។",
            "quick_label_kh": f"ឈ្មោះប៊ូតុងស្រាប់ '{value}' មានរួចហើយ (Intent: {dup.intent_key})!",
            "quick_label_en": f"Quick label '{value}' មានរួចហើយ (Intent: {dup.intent_key})!",
        }
        return jsonify({
            "ok": True,
            "exists": True,
            "invalid": False,
            "existing_intent": dup.intent_key,
            "message": labels.get(field, "ទិន្នន័យនេះមានក្នុងប្រព័ន្ធរួចហើយ!"),
        }), 200

    return jsonify({"ok": True, "exists": False, "invalid": False}), 200


# ================= INDEX (LIST) =================
@chatbot_bp.route("/admin/chatbot", methods=["GET"])
@login_required
def admin_list():
    if not _is_admin_user():
        flash("អ្នកមិនមានសិទ្ធិចូលទំព័រនេះទេ។", "danger")
        return redirect(url_for("public.home"))

    q = (request.args.get("q") or "").strip()
    status = (request.args.get("status") or "").strip()
    items = ChatbotService.list_items(q=q, status=status)
    stats = ChatbotService.get_stats()

    return render_template(
        "Chat_bot_page/index.html",
        items=items,
        q=q,
        status=status,
        **stats,
    )


# ================= CREATE =================
@chatbot_bp.route("/admin/chatbot/create", methods=["GET", "POST"])
@login_required
def create():
    if not _is_admin_user():
        flash("អ្នកមិនមានសិទ្ធិចូលទំព័រនេះទេ។", "danger")
        return redirect(url_for("public.home"))

    form = ChatbotForm()
    if form.validate_on_submit():
        dup_errors = ChatbotService.validate_form_duplicates(form)
        if dup_errors:
            for field_name, msg in dup_errors.items():
                field_obj = getattr(form, field_name, None)
                if field_obj is not None:
                    field_obj.errors.append(msg)
            flash("មានទិន្នន័យស្ទួន ឬមិនត្រឹមត្រូវ សូមពិនិត្យអក្សរក្រហមខាងក្រោម!", "danger")
            return render_template("Chat_bot_page/create.html", form=form)

        try:
            ChatbotService.create_from_form(form)
            flash("បានបង្កើតសំណួរ-ចម្លើយ Chatbot ថ្មីដោយជោគជ័យ!", "success")
            return redirect(url_for("chatbot.admin_list"))
        except Exception as e:
            db.session.rollback()
            print(f"[Chatbot Create Error]: {e}")
            flash("មានបញ្ហាក្នុងការបង្កើតទិន្នន័យ សូមសាកល្បងម្ដងទៀត។", "danger")

    return render_template("Chat_bot_page/create.html", form=form)


# ================= DETAIL =================
@chatbot_bp.route("/admin/chatbot/<int:item_id>", methods=["GET"])
@login_required
def detail(item_id):
    if not _is_admin_user():
        flash("អ្នកមិនមានសិទ្ធិចូលទំព័រនេះទេ។", "danger")
        return redirect(url_for("public.home"))

    item = ChatbotService.get_by_id(item_id)
    steps_kh = [s.strip() for s in (item.steps_kh or "").splitlines() if s.strip()]
    steps_en = [s.strip() for s in (item.steps_en or "").splitlines() if s.strip()]
    kw_kh = [k.strip() for k in (item.keywords_kh or "").split(",") if k.strip()]
    kw_en = [k.strip() for k in (item.keywords_en or "").split(",") if k.strip()]

    return render_template(
        "Chat_bot_page/detail.html",
        item=item,
        steps_kh=steps_kh,
        steps_en=steps_en,
        kw_kh=kw_kh,
        kw_en=kw_en,
    )


# ================= EDIT =================
@chatbot_bp.route("/admin/chatbot/<int:item_id>/edit", methods=["GET", "POST"])
@login_required
def edit(item_id):
    if not _is_admin_user():
        flash("អ្នកមិនមានសិទ្ធិចូលទំព័រនេះទេ។", "danger")
        return redirect(url_for("public.home"))

    item = ChatbotService.get_by_id(item_id)
    form = ChatbotForm(obj=item)

    if form.validate_on_submit():
        dup_errors = ChatbotService.validate_form_duplicates(form, exclude_id=item.id)
        if dup_errors:
            for field_name, msg in dup_errors.items():
                field_obj = getattr(form, field_name, None)
                if field_obj is not None:
                    field_obj.errors.append(msg)
            flash("មានទិន្នន័យស្ទួន ឬមិនត្រឹមត្រូវ សូមពិនិត្យអក្សរក្រហមខាងក្រោម!", "danger")
            return render_template("Chat_bot_page/edit.html", form=form, item=item)

        try:
            ChatbotService.update_from_form(item, form)
            flash("បានកែសម្រួលសំណួរ-ចម្លើយ Chatbot ដោយជោគជ័យ!", "success")
            return redirect(url_for("chatbot.admin_list"))
        except Exception as e:
            db.session.rollback()
            print(f"[Chatbot Edit Error]: {e}")
            flash("មានបញ្ហាក្នុងការកែសម្រួលទិន្នន័យ សូមសាកល្បងម្ដងទៀត។", "danger")

    return render_template("Chat_bot_page/edit.html", form=form, item=item)


# ================= DELETE CONFIRM & DELETE =================
@chatbot_bp.route("/admin/chatbot/<int:item_id>/delete", methods=["GET", "POST"])
@login_required
def delete(item_id):
    if not _is_admin_user():
        flash("អ្នកមិនមានសិទ្ធិធ្វើសកម្មភាពនេះទេ។", "danger")
        return redirect(url_for("public.home"))

    item = ChatbotService.get_by_id(item_id)

    if request.method == "POST":
        try:
            ChatbotService.delete_item(item)
            flash("បានលុបសំណួរ-ចម្លើយចេញពី tbl_chatbot រួចរាល់។", "success")
            return redirect(url_for("chatbot.admin_list"))
        except Exception as e:
            db.session.rollback()
            print(f"[Chatbot Delete Error]: {e}")
            flash("មិនអាចលុបទិន្នន័យបានទេ។", "danger")
            return redirect(url_for("chatbot.admin_list"))

    return render_template("Chat_bot_page/delete_confirm.html", item=item)


# ================= TOGGLE STATUS =================
@chatbot_bp.route("/admin/chatbot/<int:item_id>/toggle", methods=["POST"])
@login_required
def toggle(item_id):
    if not _is_admin_user():
        return redirect(url_for("public.home"))

    try:
        item = ChatbotService.get_by_id(item_id)
        ChatbotService.toggle_status(item)
        flash("បានប្តូរស្ថានភាពដោយជោគជ័យ។", "success")
    except Exception as e:
        db.session.rollback()
        print(f"[Chatbot Toggle Error]: {e}")
        flash("មិនអាចប្តូរស្ថានភាពបានទេ។", "danger")

    return redirect(url_for("chatbot.admin_list"))