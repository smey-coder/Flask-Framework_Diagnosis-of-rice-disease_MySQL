from collections import defaultdict
import csv
from datetime import datetime
import io
from pathlib import Path

from sqlalchemy import func, or_
from sqlalchemy.orm import contains_eager
from app.models.diseases import DiseaseTable
from app.models.rule_conditions import RuleConditionsTable
from app.models.rules import RulesTable
from extensions import db

from flask import (
    Blueprint, Response, abort, current_app, render_template,
    redirect, send_file, session, url_for, flash, request
)
from flask_login import login_required

from app.forms.rule_condition_form import (
    RuleConditionCreateForm,
    RuleConditionEditForm,
    RuleConditionConfirmDeleteForm
)
from app.models.symptoms import SymptomsTable
from app.services.rule_condition_service import RuleConditionService
from app.decorators.access import role_required, permission_required
rule_condition_bp = Blueprint("rule_condition",__name__,url_prefix="/admin/rule-conditions")

# ====================== EXPORT SETTINGS (adjust to YOUR RulesTable) ======================
EXPORT_PERMISSION = "VIEW_RULE_CONDITION"      # create "EXPORT_RULE_CONDITION" later if you want a separate right
RULE_DISEASE_FK = "disease_id"                 # column on RulesTable that points to the disease
RULE_LABEL_FIELDS = ("rule_code", "code", "rule_name", "name")   # first existing field is the label
RULE_CF_FIELDS = ("cf", "rule_cf", "certainty_factor", "cf_value")
DISEASE_IMG_DIR = "images/diseases"            # under /static
SYMPTOM_IMG_DIR = "images/symptoms"
PDF_INCLUDE_IMAGES = True                      # False = faster PDF if images are on a cloud host
MAX_ZIP_ROWS = 2000   
# =========================================================================================
# ===================== INDEX =====================
@rule_condition_bp.route("/")
@login_required
@role_required("Admin", "Expert")
@permission_required("VIEW_RULE_CONDITION")
def index():
    try:
        page = request.args.get("page", 1, type=int)
        search = request.args.get("search","",type=str).strip()
        active_value = request.args.get("active","",type=str).strip()

        # Convert active filter to integer
        if active_value in ("0", "1"):
            active_only = int(active_value)
        else:
            active_only = None

        pagination = RuleConditionService.paginate(
            page=page,
            per_page=10,
            search=search if search else None,
            active_only=active_only
        )
        stats = _stats(search, active_only)

        return render_template(
            "rule_condition_page/index.html",
            rule_conditions=pagination.items,
            pagination=pagination,
            search=search,
            active_only=active_only,
            stats=stats,
            keep={"search": search, "active": "" if active_only is None else active_only},
            grouped_symptoms=get_grouped_symptoms()
        )
    except Exception as e:
        print(f"Rule Condition Index Error: {e}")
        flash("Unable to load rule conditions.","danger")
        return redirect(url_for("rule_condition.index"))

# ===================== CREATE =====================

@rule_condition_bp.route("/create", methods=["GET", "POST"])
@login_required
@role_required("Admin", "Expert")
@permission_required("CREATE_RULE_CONDITION")
def create():
    form = RuleConditionCreateForm()
    if form.validate_on_submit():
        try:
            RuleConditionService.create(form.data)
            flash("Rule condition created successfully.", "success")
            return redirect(url_for("rule_condition.index"))
        except Exception as e:
            flash(str(e), "danger")


    # ទាញយក Symptom Data ជាមួយ Disease Information
    grouped_symptoms = RuleConditionService.get_symptoms_grouped_with_diseases()
    return render_template(
        "rule_condition_page/create.html",
        form=form,
        grouped_symptoms=grouped_symptoms
    )

# ===================== DETAIL =====================

@rule_condition_bp.route("/<int:id>")
@login_required
@role_required("Admin", "Expert")
@permission_required("DETAIL_RULE_CONDITION")
def detail(id: int):
    rule_condition = RuleConditionService.get_by_id(id)
    return render_template(
        "rule_condition_page/detail.html",
        rule_condition=rule_condition,
        grouped_symptoms=get_grouped_symptoms()
    )

# ===================== EDIT =====================

@rule_condition_bp.route("/<int:id>/edit", methods=["GET", "POST"])
@login_required
@role_required("Admin", "Expert")
@permission_required("EDIT_RULE_CONDITION")
def edit(id: int):
    # Fetch the existing rule condition
    rule_condition = RuleConditionService.get_by_id(id)

    # Pass rule_condition as required positional argument
    form = RuleConditionEditForm(rule_condition=rule_condition)

    # Pre-populate form fields on GET
    if request.method == "GET":
        form.rule_id.data = rule_condition.rule_id
        form.symptom_id.data = rule_condition.symptom_id
        form.is_active.data = rule_condition.is_active

    # On POST, validate and update
    if form.validate_on_submit():
        try:
            RuleConditionService.update(rule_condition, form.data)
            flash("Rule condition updated successfully.", "success")
            return redirect(url_for("rule_condition.index"))
        except Exception as e:
            flash(str(e), "danger")

    return render_template(
        "rule_condition_page/edit.html",
        form=form,
        rule_condition=rule_condition,
        grouped_symptoms=get_grouped_symptoms()
    )

# ===================== DELETE =====================

@rule_condition_bp.route("/<int:id>/delete", methods=["GET", "POST"])
@login_required
@role_required("Admin", "Expert")
@permission_required("DELETE_RULE_CONDITION")
def delete(id: int):
    rule_condition = RuleConditionService.get_by_id(id)
    form = RuleConditionConfirmDeleteForm()

    if form.validate_on_submit():
        try:
            RuleConditionService.delete(rule_condition)
            flash("Rule condition deleted successfully.", "success")
            return redirect(url_for("rule_condition.index"))
        except Exception as e:
            flash(str(e), "danger")

    return render_template(
        "rule_condition_page/delete_confirm.html",
        form=form,
        rule_condition=rule_condition,
        grouped_symptoms=get_grouped_symptoms()
    )

# ===================== TOGGLE ACTIVE =====================

@rule_condition_bp.route("/<int:id>/toggle", methods=["POST"])
@login_required
@role_required("Admin", "Expert")
@permission_required("TOGGLE_RULE_CONDITION")
def toggle(id: int):
    rule_condition = RuleConditionService.get_by_id(id)
    RuleConditionService.toggle_active(rule_condition)

    flash("Rule condition status updated.", "info")
    return redirect(url_for("rule_condition.index"))

def get_grouped_symptoms():
    symptoms = db.session.execute(
        db.select(SymptomsTable).order_by(SymptomsTable.symptom_group)
    ).scalars().all()

    grouped = defaultdict(list)

    for s in symptoms:
        label = f"{s.name_kh} ({s.name_eng})" if s.name_eng else s.name_kh
        grouped[s.symptom_group].append((s.id, label))

    return grouped


@rule_condition_bp.route("/preview", methods=["GET", "POST"])
@login_required
@role_required("Admin", "Expert")
@permission_required("PREVIEW_RULE_CONDITION")
def preview_rule_condition():

    data = session.get("rule_data")

    if not data:
        return redirect(url_for("rule_condition.create_rule_condition"))

    symptoms = db.session.execute(
        db.select(SymptomsTable).where(SymptomsTable.id.in_(data["symptoms"]))
    ).scalars().all()

    if request.method == "POST":

        new_rule = RuleConditionsTable(
            name=data["name"]
        )

        db.session.add(new_rule)
        db.session.flush()

        # link symptoms
        for s in symptoms:
            new_rule.symptoms.append(s)

        db.session.commit()
        session.pop("rule_data", None)

        return redirect(url_for("rule_condition.index"))
    return render_template(
        "rule_condition_page/preview.html",
        rule=data,
        symptoms=symptoms
    )

# =====================================================================================
#                                   EXPORT (CSV / PDF)
# =====================================================================================

def _first_attr(obj, names, default=None):
    for n in names:
        v = getattr(obj, n, None)
        if v is not None:
            return v
    return default


def _is_url(v):
    return bool(v) and v.startswith(("http://", "https://"))


def _web_image(filename, folder):
    """Absolute URL for the page / CSV ("" when there is no image)."""
    if not filename:
        return ""
    if _is_url(filename):
        return filename
    return url_for("static", filename=f"{folder}/{filename}", _external=True)


def _pdf_image(filename, folder):
    """file:// path for local images (fast, offline), the URL for cloud images."""
    if not PDF_INCLUDE_IMAGES or not filename:
        return None
    if _is_url(filename):
        return filename
    path = Path(current_app.static_folder) / folder / filename
    return path.as_uri() if path.exists() else None


def _fmt(dt):
    return dt.strftime("%d-%b-%Y %H:%M") if dt else ""


def _stamp():
    return datetime.now().strftime("%Y%m%d_%H%M")


def _disease_for(rule):
    """Disease of a rule: use the relationship if you have one, else look it up by FK."""
    d = getattr(rule, "disease", None)
    if d is None:
        fk = getattr(rule, RULE_DISEASE_FK, None)
        if fk:
            d = db.session.get(DiseaseTable, fk)
    return d


def _row(c, d, web=False):
    """RuleCondition (+ disease) -> flat dict used by the page, CSV and PDF."""
    rule, sym = c.rule, c.symptom
    row = {
        "condition_id": c.id,
        "rule_id": rule.id,
        "rule_label": str(_first_attr(rule, RULE_LABEL_FIELDS) or f"R{rule.id}"),
        "rule_cf": _first_attr(rule, RULE_CF_FIELDS),
        "disease_id": d.id if d else None,
        "disease_kh": d.name_kh if d else "",
        "disease_eng": (d.name_eng or "") if d else "",
        "disease_image": d.image if d and d.image else "",
        "symptom_id": sym.id,
        "symptom_kh": sym.name_kh,
        "symptom_eng": sym.name_eng or "",
        "symptom_group": sym.symptom_group,
        "symptom_image": sym.image or "",
        "is_active": c.is_active,
        "created_at": c.created_at,
        "updated_at": c.updated_at,
    }
    if web:
        row["disease_img_url"] = _web_image(row["disease_image"], DISEASE_IMG_DIR)
        row["symptom_img_url"] = _web_image(row["symptom_image"], SYMPTOM_IMG_DIR)
    return row


def _base_query(search, active_only):
    """Same filters as the page: ?search=...&active=0|1 (all matching rows, no paging)."""
    disease_fk = getattr(RulesTable, RULE_DISEASE_FK)
    query = (
        db.session.query(RuleConditionsTable, DiseaseTable)
        .join(RulesTable, RuleConditionsTable.rule_id == RulesTable.id)
        .join(SymptomsTable, RuleConditionsTable.symptom_id == SymptomsTable.id)
        .outerjoin(DiseaseTable, disease_fk == DiseaseTable.id)
    )
    if search:
        like = f"%{search}%"
        query = query.filter(or_(
            SymptomsTable.name_kh.ilike(like), SymptomsTable.name_eng.ilike(like),
            DiseaseTable.name_kh.ilike(like), DiseaseTable.name_eng.ilike(like),
        ))
    if active_only in (0, 1):
        query = query.filter(RuleConditionsTable.is_active.is_(bool(active_only)))
    return query


def _request_filters():
    search = request.args.get("search", "", type=str).strip()
    active_value = request.args.get("active", "", type=str).strip()
    active_only = int(active_value) if active_value in ("0", "1") else None
    return search, active_only


def _filtered_rows():
    search, active_only = _request_filters()
    query = (
        _base_query(search, active_only)
        # reuse the joins so c.rule / c.symptom don't fire one query per row
        .options(contains_eager(RuleConditionsTable.rule), contains_eager(RuleConditionsTable.symptom))
        .order_by(DiseaseTable.name_kh, RulesTable.id, SymptomsTable.symptom_group, SymptomsTable.id)
    )
    rows = [_row(c, d) for c, d in query.all()]
    return rows, {"search": search, "active_only": active_only}


def _stats(search, active_only):
    """Numbers for the cards on the index page (cheap aggregate query)."""
    q = _base_query(search, active_only).with_entities(
        func.count(RuleConditionsTable.id),
        func.count(func.distinct(RuleConditionsTable.rule_id)),
        func.count(func.distinct(RuleConditionsTable.symptom_id)),
        func.count(func.distinct(DiseaseTable.id)),
    )
    total, rules, symptoms, diseases = q.one()
    return {"total": total, "rules": rules, "symptoms": symptoms, "diseases": diseases}


# ===================== EXPORT CSV =====================

@rule_condition_bp.route("/export/csv")
@login_required
@role_required("Admin", "Expert")
@permission_required(EXPORT_PERMISSION)
def export_csv():
    rows, _ = _filtered_rows()

    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([
        "Condition ID", "Rule ID", "Rule", "Rule CF",
        "Disease (Khmer)", "Disease (English)", "Disease image",
        "Symptom ID", "Symptom (Khmer)", "Symptom (English)", "Symptom group", "Symptom image",
        "Condition status", "Created at", "Updated at",
    ])
    for r in rows:
        w.writerow([
            r["condition_id"], r["rule_id"], r["rule_label"],
            "" if r["rule_cf"] is None else r["rule_cf"],
            r["disease_kh"], r["disease_eng"], _web_image(r["disease_image"], DISEASE_IMG_DIR),
            r["symptom_id"], r["symptom_kh"], r["symptom_eng"], r["symptom_group"],
            _web_image(r["symptom_image"], SYMPTOM_IMG_DIR),
            "Active" if r["is_active"] else "Inactive",
            _fmt(r["created_at"]), _fmt(r["updated_at"]),
        ])

    return Response(
        "\ufeff" + buf.getvalue(),                        # BOM -> Khmer opens correctly in Excel
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="rule_conditions_{_stamp()}.csv"'},
    )


# ===================== EXPORT PDF =====================

@rule_condition_bp.route("/export/pdf")
@login_required
@role_required("Admin", "Expert")
@permission_required(EXPORT_PERMISSION)
def export_pdf():
    try:
        from weasyprint import HTML
    except ImportError:
        return Response("PDF export needs WeasyPrint: pip install weasyprint",
                        status=501, mimetype="text/plain")

    rows, filters = _filtered_rows()

    # one block per rule: disease on top, its symptoms below
    groups, by_rule = [], {}
    for r in rows:
        g = by_rule.get(r["rule_id"])
        if g is None:
            g = {
                "rule_label": r["rule_label"], "rule_cf": r["rule_cf"],
                "disease_kh": r["disease_kh"], "disease_eng": r["disease_eng"],
                "disease_thumb": _pdf_image(r["disease_image"], DISEASE_IMG_DIR),
                "items": [],
            }
            by_rule[r["rule_id"]] = g
            groups.append(g)
        r["symptom_thumb"] = _pdf_image(r["symptom_image"], SYMPTOM_IMG_DIR)
        g["items"].append(r)

    html = render_template(
        "rule_condition_page/export_pdf.html",
        groups=groups, filters=filters,
        generated_at=datetime.now().strftime("%d-%b-%Y %H:%M"),
        total=len(rows),
        rule_count=len(groups),
        disease_count=len({r["disease_id"] for r in rows if r["disease_id"]}),
        active_count=sum(1 for r in rows if r["is_active"]),
    )
    pdf = HTML(string=html, base_url=current_app.root_path).write_pdf()

    return Response(
        pdf, mimetype="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="rule_conditions_{_stamp()}.pdf"'},
    )


# ===================== EXPORT ZIP (folder per disease, images with names below) =====================

@rule_condition_bp.route("/export/zip")
@login_required
@role_required("Admin", "Expert")
@permission_required(EXPORT_PERMISSION)
def export_zip():
    try:
        # file lives in app/services/rule_condition_export_zip.py
        from app.services.rule_condition_export_zip_service import build_zip, ExportUnavailable
    except ImportError:
        return Response("Missing app/services/rule_condition_export_zip.py",
                        status=501, mimetype="text/plain")

    rows, filters = _filtered_rows()
    if not rows:
        return Response("មិនមានទិន្នន័យសម្រាប់នាំចេញ (nothing to export for these filters).",
                        status=404, mimetype="text/plain")
    if len(rows) > MAX_ZIP_ROWS:
        return Response(f"Too many rows ({len(rows)}). Narrow the filters to at most {MAX_ZIP_ROWS}.",
                        status=413, mimetype="text/plain")

    parts = []
    if filters["search"]:
        parts.append(f'search="{filters["search"]}"')
    if filters["active_only"] is not None:
        parts.append("active" if filters["active_only"] == 1 else "inactive")

    try:
        buf, _info = build_zip(rows, current_app.static_folder, ", ".join(parts))
    except ExportUnavailable as e:
        return Response(str(e), status=501, mimetype="text/plain")

    return send_file(
        buf,
        mimetype="application/zip",
        as_attachment=True,
        download_name=f"rule_conditions_{_stamp()}.zip",
    )