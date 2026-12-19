import csv
from datetime import datetime
import io
import logging
import os
import uuid
from flask import (
    Blueprint,
    Response,
    abort,
    current_app,
    render_template,
    redirect,
    url_for,
    flash,
    request,
)
from flask_login import login_required
from sqlalchemy import or_
from werkzeug.datastructures import CombinedMultiDict
from werkzeug.utils import secure_filename

from app.forms.symptom_forms import (
    SymptomCreateForm,
    SymptomEditForm,
    SymptomConfirmDeleteForm,
    SymptomSearchForm,
)
from app.models.symptoms import SymptomsTable
from app.services.symptom_service import SymptomService
from app.decorators.access import role_required, permission_required

logger = logging.getLogger("app")

symptom_bp = Blueprint("tbl_symptoms", __name__, url_prefix="/symptoms")

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


# ---------- INDEX / SEARCH ---------- #
@symptom_bp.route("/", methods=["GET"])
@login_required
@role_required("Admin", "Expert")
@permission_required("VIEW_SYMPTOM")
def index():
    try:
        form = SymptomSearchForm(request.args)
        page = request.args.get("page", 1, type=int)

        # Handle search filters
        symptom_name = request.args.get("symptom_name", "").strip()
        symptom_group = request.args.get("symptom_group", "").strip()
        is_active = request.args.get("is_active", None)

        if symptom_name or symptom_group or is_active is not None:
            pagination = SymptomService.search_symptoms(
                symptom_name=symptom_name,
                symptom_group=symptom_group,
                is_active=is_active,
                page=page,
                per_page=10,
            )
        else:
            pagination = SymptomService.get_symptom_all(page=page, per_page=10)

        return render_template(
            "symptom_page/index.html",
            pagination=pagination,
            symptoms=pagination.items,
            form=form,
            total=pagination.total,
            q=symptom_name,
            group=symptom_group,
            status=is_active or "",
        )
    except Exception as e:
        logger.error(f"Symptom Load Error: {e}")
        flash("Can't load symptoms list.", "danger")
        return redirect(url_for("admin.dashboard"))


# ---------- DETAIL ---------- #
@symptom_bp.route("/<int:symptom_id>")
@login_required
@role_required("Admin", "Expert")
@permission_required("DETAIL_SYMPTOM")
def detail(symptom_id: int):
    try:
        symptom = SymptomService.get_symptom_by_id(symptom_id)
        if symptom is None:
            abort(404)
        return render_template("symptom_page/detail.html", symptom=symptom)
    except Exception as e:
        logger.error(f"Symptom Detail Error: {e}")
        flash("An error occurred while loading symptom details.", "danger")
        return redirect(url_for("tbl_symptoms.index"))


# ---------- CREATE ---------- #
@symptom_bp.route("/create", methods=["GET", "POST"])
@login_required
@role_required("Admin", "Expert")
@permission_required("CREATE_SYMPTOM")
def create():
    # Fix: Instantiate form object with parentheses
    form = SymptomCreateForm()

    if form.validate_on_submit():
        try:
            # Retrieve uploaded image file directly or via WTForms
            image_file = request.files.get("image") or form.image.data

            SymptomService.create_symptom(
                name_kh=form.name_kh.data.strip(),
                name_eng=form.name_eng.data.strip() if form.name_eng.data else None,
                symptom_group=form.symptom_group.data,
                description=form.description.data,
                is_active=form.is_active.data,
                image_file=image_file,
            )
            flash("Symptom created successfully!", "success")
            return redirect(url_for("tbl_symptoms.index"))
        except ValueError as ve:
            flash(str(ve), "danger")
        except Exception as e:
            logger.error(f"Error creating symptom: {e}")
            flash("Failed to create symptom.", "danger")

    return render_template("symptom_page/create.html", form=form)


# ---------- EDIT ---------- #
@symptom_bp.route("/<int:symptom_id>/edit", methods=["GET", "POST"])
@login_required
@role_required("Admin", "Expert")
@permission_required("EDIT_SYMPTOM")
def edit(symptom_id: int):
    symptom = SymptomService.get_symptom_by_id(symptom_id)
    if symptom is None:
        abort(404)

    # Combine request.form and request.files so WTForms captures file uploads
    formdata = CombinedMultiDict([request.form, request.files]) if request.method == "POST" else None

    form = SymptomEditForm(
        formdata=formdata,
        obj=symptom,
        original_symptom=symptom,
    )

    if form.validate_on_submit():
        try:
            data = {
                "name_kh": form.name_kh.data.strip(),
                "name_eng": form.name_eng.data.strip() if form.name_eng.data else None,
                "symptom_group": form.symptom_group.data,
                "description": form.description.data,
                "is_active": form.is_active.data,
            }

            # Capture image from form or request.files
            image_file = form.image.data or request.files.get("image")

            updated_symptom = SymptomService.update_symptom(
                symptom_id=symptom.id,
                data=data,
                image_file=image_file,
            )

            flash(
                f"Symptom '{updated_symptom.name_kh}' was updated successfully.",
                "success",
            )
            return redirect(
                url_for("tbl_symptoms.detail", symptom_id=updated_symptom.id)
            )
        except ValueError as ve:
            flash(str(ve), "danger")
        except Exception as e:
            logger.error(f"Symptom Edit Error: {e}")
            flash("Failed to update symptom.", "danger")

    return render_template(
        "symptom_page/edit.html", form=form, symptom=symptom
    )


# ---------- DELETE CONFIRM ---------- #
@symptom_bp.route("/<int:symptom_id>/delete", methods=["GET"])
@login_required
@role_required("Admin", "Expert")
@permission_required("DELETE_SYMPTOM")
def delete_confirm(symptom_id: int):
    try:
        symptom = SymptomService.get_symptom_by_id(symptom_id)
        if symptom is None:
            abort(404)
        form = SymptomConfirmDeleteForm(symptom_to_delete=symptom)
        return render_template(
            "symptom_page/delete_confirm.html", form=form, symptom=symptom
        )
    except Exception as e:
        logger.error(f"Symptom Delete Confirm Error: {e}")
        flash("Can't load delete confirmation page.", "danger")
        return redirect(url_for("tbl_symptoms.index"))


# ---------- DELETE EXECUTE ---------- #
@symptom_bp.route("/<int:symptom_id>/delete", methods=["POST"])
@login_required
@role_required("Admin", "Expert")
@permission_required("DELETE_SYMPTOM")
def delete(symptom_id: int):
    try:
        SymptomService.delete_symptom(symptom_id)
        flash("Symptom was deleted successfully.", "success")
    except ValueError as ve:
        flash(str(ve), "danger")
    except Exception as e:
        logger.error(f"Symptom Delete Error: {e}")
        flash("Failed to delete symptom.", "danger")

    return redirect(url_for("tbl_symptoms.index"))

# ---------------------------------------------------------------------------
# Shared query: index page and both exports always show the same rows.
# ---------------------------------------------------------------------------
def _filtered_symptoms():
    q = (request.args.get("q") or request.args.get("symptom_name") or "").strip()
    group = (
        request.args.get("group")
        or request.args.get("symptom_group")
        or ""
    ).strip()
    status = (
        request.args.get("status")
        or request.args.get("is_active")
        or ""
    ).strip().lower()

    query = SymptomsTable.query
    if q:
        like = f"%{q}%"
        query = query.filter(or_(SymptomsTable.name_kh.ilike(like),
                                 SymptomsTable.name_eng.ilike(like)))
    if group:
        query = query.filter(SymptomsTable.symptom_group == group)
    if status == "active":
        query = query.filter(SymptomsTable.is_active.is_(True))
    elif status == "inactive":
        query = query.filter(SymptomsTable.is_active.is_(False))

    return (query.order_by(SymptomsTable.symptom_group, SymptomsTable.id).all(),
            {"q": q, "group": group, "status": status})
def _stamp():
    return datetime.now().strftime("%Y%m%d_%H%M")
def _fmt(dt):
    return dt.strftime("%d-%b-%Y %H:%M") if dt else ""

# --------------------------------------------------------------------------
# CSV export (UTF-8 with BOM so Khmer opens correctly in Excel)
# ---------------------------------------------------------------------------
@symptom_bp.route("/export/csv")
@login_required
@role_required("Admin", "Expert")
@permission_required("VIEW_SYMPTOM")
def export_csv():
    symptoms, _ = _filtered_symptoms()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["ID", "Name (Khmer)", "Name (English)", "Group",
                     "Description", "Status", "Created at", "Updated at"])
    for s in symptoms:
        writer.writerow([
            s.id, s.name_kh, s.name_eng or "", s.symptom_group,
            (s.description or "").replace("\r", " ").replace("\n", " "),
            "Active" if s.is_active else "Inactive",
            _fmt(s.created_at), _fmt(s.updated_at),
        ])

    data = "\ufeff" + buf.getvalue()
    return Response(
        data,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="symptoms_{_stamp()}.csv"'},
    )
# ---------------------------------------------------------------------------
# PDF export (WeasyPrint renders Khmer correctly; ReportLab does not)
# ---------------------------------------------------------------------------
@symptom_bp.route("/export/pdf")
@login_required
@role_required("Admin", "Expert")
@permission_required("VIEW_SYMPTOM")
def export_pdf():
    try:
        from weasyprint import HTML
    except ImportError:
        logger.exception("PDF export is unavailable because WeasyPrint is not installed")
        return Response(
            "PDF export is unavailable because WeasyPrint is not installed.",
            status=501,
            mimetype="text/plain",
        )

    symptoms, filters = _filtered_symptoms()
    html = render_template(
        "symptom_page/export_pdf.html",
        symptoms=symptoms, filters=filters,
        generated_at=datetime.now().strftime("%d-%b-%Y %H:%M"),
        total=len(symptoms),
        active_count=sum(1 for s in symptoms if s.is_active),
    )
    # base_url = app folder, so the font url("static/fonts/...") is read from disk
    try:
        pdf = HTML(string=html, base_url=current_app.root_path).write_pdf()
    except OSError as exc:
        logger.exception("PDF export failed because the rendering library is unavailable")
        return Response(
            f"PDF export failed: {exc}",
            status=503,
            mimetype="text/plain",
        )

    return Response(
        pdf,
        mimetype="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="symptoms_{_stamp()}.pdf"'},
    )