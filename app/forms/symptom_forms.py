from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import StringField, TextAreaField, SubmitField, SelectField, BooleanField
from wtforms.validators import DataRequired, Length, ValidationError, Optional

from extensions import db
from app.models.symptoms import SymptomsTable

# Symptom organ group choices (Bilingual English & Khmer)
SYMPTOM_GROUP = [
    ("Leaf(ស្លឹក)", "Leaf(ស្លឹក)"),
    ("Stem(ដើម)", "Stem(ដើម)"),
    ("Root(ឬស)", "Root(ឬស)"),
    ("Grain(គ្រាប់)", "Grain(គ្រាប់)"),
]

ALLOWED_IMAGE_EXTENSIONS = ["jpg", "jpeg", "png", "gif", "webp"]


class SymptomCreateForm(FlaskForm):
    """Form for creating a new symptom"""

    name_kh = StringField(
        "Symptom Name (Khmer)",
        validators=[DataRequired(), Length(min=3, max=200)],
        filters=[lambda value: value.strip() if value else value],
        render_kw={"placeholder": "Enter the Khmer symptom name"}
    )

    name_eng = StringField(
        "Symptom Name (English, optional)",
        validators=[Optional(), Length(max=200)],
        filters=[lambda value: value.strip() if value else value],
        render_kw={"placeholder": "Enter the English symptom name"}
    )

    symptom_group = SelectField(
        "Symptom Group",
        validators=[DataRequired()],
        choices=SYMPTOM_GROUP,
        render_kw={"class": "form-select"}
    )

    description = TextAreaField(
        "Description",
        validators=[Length(max=1000)],
        render_kw={
            "placeholder": "Describe the symptom in detail",
            "rows": 5
        }
    )

    image = FileField(
        "Symptom Image",
        validators=[
            Optional(),
            FileAllowed(ALLOWED_IMAGE_EXTENSIONS, "Images only! (jpg, jpeg, png, gif, webp)")
        ],
        render_kw={"class": "form-control"}
    )

    is_active = BooleanField(
        "Active",
        default=True
    )

    submit = SubmitField("Save")

    def validate_name_kh(self, field):
        exists = db.session.scalar(
            db.select(SymptomsTable).filter(SymptomsTable.name_kh == field.data)
        )
        if exists:
            raise ValidationError("This Khmer symptom name already exists.")

    def validate_name_eng(self, field):
        if not field.data:
            return
        exists = db.session.scalar(
            db.select(SymptomsTable).filter(SymptomsTable.name_eng == field.data)
        )
        if exists:
            raise ValidationError("This English symptom name already exists.")


class SymptomEditForm(FlaskForm):
    """Form for editing an existing symptom"""

    name_kh = StringField(
        "Symptom Name (Khmer)",
        validators=[DataRequired(), Length(min=3, max=200)],
        filters=[lambda value: value.strip() if value else value],
        render_kw={"placeholder": "Enter the Khmer symptom name"}
    )

    name_eng = StringField(
        "Symptom Name (English, optional)",
        validators=[Optional(), Length(max=200)],
        filters=[lambda value: value.strip() if value else value],
        render_kw={"placeholder": "Enter the English symptom name"}
    )

    symptom_group = SelectField(
        "Symptom Group",
        validators=[DataRequired()],
        choices=SYMPTOM_GROUP,
        render_kw={"class": "form-select"}
    )

    description = TextAreaField(
        "Description",
        validators=[Length(max=1000)],
        render_kw={
            "placeholder": "Describe the symptom in detail",
            "rows": 5
        }
    )

    image = FileField(
        "Symptom Image",
        validators=[
            Optional(),
            FileAllowed(["jpg", "jpeg", "png", "gif", "webp"], "Images only!")
        ]
    )

    is_active = BooleanField(
        "Active",
        default=True
    )

    submit = SubmitField("Update Symptom")

    def __init__(self, original_symptom: SymptomsTable, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.original_symptom = original_symptom

    def validate_name_kh(self, field):
        if field.data != self.original_symptom.name_kh:
            exists = db.session.scalar(
                db.select(SymptomsTable).filter(
                    SymptomsTable.name_kh == field.data,
                    SymptomsTable.id != self.original_symptom.id,
                )
            )
            if exists:
                raise ValidationError("This Khmer symptom name already exists.")

    def validate_name_eng(self, field):
        if not field.data or field.data == self.original_symptom.name_eng:
            return
        exists = db.session.scalar(
            db.select(SymptomsTable).filter(
                SymptomsTable.name_eng == field.data,
                SymptomsTable.id != self.original_symptom.id,
            )
        )
        if exists:
            raise ValidationError("This English symptom name already exists.")


class SymptomConfirmDeleteForm(FlaskForm):
    """Form for confirming deletion of a symptom"""

    name_kh = StringField(
        "Symptom Name (Khmer)",
        validators=[DataRequired(), Length(min=3, max=200)],
        render_kw={"placeholder": "Enter the Khmer symptom name to confirm deletion"}
    )

    submit = SubmitField("Delete Symptom")

    def __init__(self, symptom_to_delete: SymptomsTable, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.symptom_to_delete = symptom_to_delete

    def validate_name_kh(self, field):
        if field.data != self.symptom_to_delete.name_kh:
            raise ValidationError("Khmer symptom name does not match. Deletion cancelled.")


class SymptomSearchForm(FlaskForm):
    """Form for searching symptoms"""

    search_query = StringField(
        "Search Symptoms (Khmer or English)",
        validators=[DataRequired(), Length(min=1, max=100)],
        render_kw={"placeholder": "Search by Khmer or English name"}
    )

    submit = SubmitField("Search")