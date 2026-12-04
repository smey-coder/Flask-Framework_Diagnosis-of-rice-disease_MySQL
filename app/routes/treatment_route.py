from flask import Blueprint, abort, jsonify, render_template, redirect, url_for, flash, request, current_app
from flask_login import login_required
from werkzeug.datastructures import FileStorage

from app.forms.treatment_forms import TreatmentCreateForm, TreatmentEditForm, TreatmentConfirmDeleteForm, disease_choices
from app.services.treatment_service import TreatmentService

from app.decorators.access import role_required, permission_required

treatment_bp = Blueprint("treatment", __name__, url_prefix="/admin/treatments")

@treatment_bp.route("/")
@login_required
@role_required("Admin", "Expert")
@permission_required("VIEW_TREATMENT")
def index():
    treatments = TreatmentService.get_all()
    return render_template("treatment_page/index.html", treatments=treatments)

@treatment_bp.route("/create", methods=["GET", "POST"])
@login_required
@role_required("Admin", "Expert")
@permission_required("CREATE_TREATMENT")
def create():
    form = TreatmentCreateForm()
    form.disease_id.choices = disease_choices()

    if form.validate_on_submit():
        try:
            image_file = form.image.data
            TreatmentService.create({
                "disease_id": form.disease_id.data,
                "treatment_type": form.treatment_type.data,
                "description": form.description.data,
                "priority": form.priority.data,
                "method": form.method.data,
                "min_cf": form.min_cf.data,
                "active_ingredient": form.active_ingredient.data,
                "phi_days": form.phi_days.data,
                "safety_precautions": form.safety_precautions.data,
                "is_active": form.is_active.data
            }, image_file)
            flash("Treatment created successfully.", "success")
            return redirect(url_for("treatment.index"))
        except Exception as e:
            flash(str(e), "danger")

    return render_template("treatment_page/create.html", form=form)

@treatment_bp.route("/<int:id>/edit", methods=["GET", "POST"])
@login_required
@role_required("Admin", "Expert")
@permission_required("EDIT_TREATMENT")
def edit(id):
    treatment = TreatmentService.get_by_id(id)
    if treatment is None:
        abort(404)

    form = TreatmentEditForm(obj=treatment)
    form.disease_id.choices = disease_choices()

    if request.method == "GET":
        form.disease_id.data = treatment.disease_id
        form.treatment_type.data = treatment.treatment_type
        form.description.data = treatment.description
        form.priority.data = treatment.priority
        form.method.data = treatment.method
        form.is_active.data = treatment.is_active

    if form.validate_on_submit():
        try:
            image_file = form.image.data if isinstance(form.image.data, FileStorage) else None
            TreatmentService.update(treatment, {
                "disease_id": form.disease_id.data,
                "treatment_type": form.treatment_type.data,
                "description": form.description.data,
                "priority": form.priority.data,
                "method": form.method.data,
                "min_cf": form.min_cf.data,
                "active_ingredient": form.active_ingredient.data,
                "phi_days": form.phi_days.data,
                "safety_precautions": form.safety_precautions.data,
                "is_active": form.is_active.data
            }, image_file)
            flash("Treatment updated successfully.", "success")
            return redirect(url_for("treatment.index"))
        except Exception as e:
            flash(str(e), "danger")

    return render_template("treatment_page/edit.html", form=form, treatment=treatment)

@treatment_bp.route("/<int:id>")
@login_required
@role_required("Admin", "Expert")
@permission_required("DETAIL_TREATMENT")
def detail(id):
    treatment = TreatmentService.get_by_id(id)
    if treatment is None:
        abort(404)
    return render_template("treatment_page/detail.html", treatment=treatment)

@treatment_bp.route("/<int:id>/delete", methods=["GET", "POST"])
@login_required
@role_required("Admin", "Expert")
@permission_required("DELETE_TREATMENT")
def delete(id):
    treatment = TreatmentService.get_by_id(id)
    if treatment is None:
        abort(404)

    form = TreatmentConfirmDeleteForm()

    if form.validate_on_submit():
        try:
            TreatmentService.delete(treatment)
            flash("Treatment deleted successfully.", "success")
            return redirect(url_for("treatment.index"))
        except Exception as e:
            flash(str(e), "danger")

    return render_template("treatment_page/delete_confirm.html", form=form, treatments=treatment)

@treatment_bp.route('/api/treatments/all', methods=['GET'])
@login_required
@role_required("Admin", "Expert")
@permission_required("VIEW_TREATMENT")
def get_all_treatments():
    try:
        treatments = TreatmentService.get_all()
        data = []
        for t in treatments:
            disease_name = "N/A"
            if t.disease:
                disease_name = t.disease.name_kh
                if t.disease.name_eng:
                    disease_name = f"{disease_name} ({t.disease.name_eng})"

            data.append({
                "id": t.id,
                "disease": disease_name,
                "type": t.treatment_type or "",
                "method": t.method or "",
                "description": t.description or "",
                "priority": f"Priority {t.priority}",
                "status": "Active" if t.is_active else "Inactive"
            })
            
        return jsonify(data), 200

    except Exception as e:
        current_app.logger.exception("Error fetching treatments for PDF export")
        return jsonify({"error": "Failed to fetch treatment records", "details": str(e)}), 500