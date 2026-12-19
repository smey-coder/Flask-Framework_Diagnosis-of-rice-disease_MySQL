from flask_wtf.file import FileField, FileAllowed, FileRequired
from wtforms import BooleanField, SelectField, StringField, SubmitField, TextAreaField, ValidationError
from flask_wtf import FlaskForm
from wtforms.validators import DataRequired, Length, Optional
from app.models.diseases import DiseaseTable
from extensions import db

# Disease severity level choices
SEVERITY_CHOICES = [
    ("None(គ្មាន)", "None(គ្មាន)"),
    ("Low(ទាប)", "Low(ទាប)"),
    ("Medium(មធ្យម)", "Medium(មធ្យម)"),
    ("High(ខ្ពស់)", "High(ខ្ពស់)"),
    ("Very high(ខ្ពស់ណាស់)", "Very high(ខ្ពស់ណាស់)"),
]


# Disease type choices
DISEASE_TYPE_CHOICES = [
    ("Healthy(មានសុខភាពល្អ)", "Healthy(មានសុខភាពល្អ)"),
    ("Fungal(ផ្សិត)", "Fungal(ផ្សិត)"),
    ("Bacterial(បាក់តេរី)", "Bacterial(បាក់តេរី)"),
    ("Viral(មេរោគ)", "Viral(មេរោគ)"),
    ("Nutrient Deficiency(កង្វះសារធាតុចិញ្ចឹំម)", "Nutrient Deficiency(កង្វះសារធាតុចិញ្ចឹំម)"),
    ("Nutrient overload(ការលើសសារធាតុចិញ្ចឹម)", "Nutrient overload(ការលើសសារធាតុចិញ្ចឹម)"),
    ("Poisoning by other substances(ការពុលសារធាតុផ្សេងៗ)", "Poisoning by other substances(ការពុលសារធាតុផ្សេងៗ)"),
]


# ===================== DISEASE CREATE FORM =====================
class DiseaseCreateForm(FlaskForm):
    """Form for creating a new disease"""
    
    name_kh = StringField(
        "Disease Name (Khmer)",
        validators=[DataRequired(), Length(min=3, max=200)],
        filters=[lambda value: value.strip() if value else value],
        render_kw={"placeholder": "Enter the Khmer disease name"}
    )

    name_eng = StringField(
        "Disease Name (English, optional)",
        validators=[Optional(), Length(max=200)],
        filters=[lambda value: value.strip() if value else value],
        render_kw={"placeholder": "Enter the English disease name"}
    )
    
    disease_type = SelectField(
        "Disease Type",
        validators=[DataRequired()],
        choices=DISEASE_TYPE_CHOICES,
        render_kw={"class": "form-control"}
    )
    
    description = TextAreaField(
        "Description",
        validators=[Length(max=1000)],
        render_kw={
            "placeholder": "Describe the disease, symptoms, and conditions",
            "rows": 5
        }
    )
    
    severity_level = SelectField(
        "Severity Level",
        validators=[DataRequired()],
        choices=SEVERITY_CHOICES,
        render_kw={"class": "form-control"}
    )
    
    image = FileField('Image', validators=[
        FileRequired(message="Image is required."),
        FileAllowed(['jpg', 'jpeg', 'png', 'gif'], 'Images only!')])
    
    is_active = BooleanField(
        "Active",
        default=True
    )
    
    submit = SubmitField("Create Disease")
    
    def validate_name_kh(self, field):
        """Ensure Khmer disease name is unique."""
        existing = db.session.scalar(
            db.select(DiseaseTable).filter(DiseaseTable.name_kh == field.data)
        )
        if existing:
            raise ValidationError("This Khmer disease name already exists.")

    def validate_name_eng(self, field):
        """Ensure a provided English disease name is unique."""
        if not field.data:
            return
        existing = db.session.scalar(
            db.select(DiseaseTable).filter(DiseaseTable.name_eng == field.data)
        )
        if existing:
            raise ValidationError("This English disease name already exists.")


# ===================== DISEASE EDIT FORM =====================
class DiseaseEditForm(FlaskForm):
    """Form for editing an existing disease"""
    
    name_kh = StringField(
        "Disease Name (Khmer)",
        validators=[DataRequired(), Length(min=3, max=200)],
        filters=[lambda value: value.strip() if value else value],
        render_kw={"placeholder": "Enter the Khmer disease name"}
    )

    name_eng = StringField(
        "Disease Name (English, optional)",
        validators=[Optional(), Length(max=200)],
        filters=[lambda value: value.strip() if value else value],
        render_kw={"placeholder": "Enter the English disease name"}
    )
    
    disease_type = SelectField(
        "Disease Type",
        validators=[DataRequired()],
        choices=DISEASE_TYPE_CHOICES,
        render_kw={"class": "form-control"}
    )
    
    description = TextAreaField(
        "Description",
        validators=[Length(max=1000)],
        render_kw={
            "placeholder": "Describe the disease, symptoms, and conditions",
            "rows": 5
        }
    )
    
    severity_level = SelectField(
        "Severity Level",
        validators=[DataRequired()],
        choices=SEVERITY_CHOICES,
        render_kw={"class": "form-control"}
    )
    
    image = FileField("Image (Optional)", validators=[
        FileAllowed(["jpg", "jpeg", "png", "gif"], "Only images are allowed.")
    ])
    
    is_active = BooleanField(
        "Active"
    )
    
    submit = SubmitField("Update Disease")
    
    def __init__(self, original_disease, *args, **kwargs):
        """Initialize form with original disease data"""
        super().__init__(*args, **kwargs)
        self.original_disease = original_disease
        
        # Pre-fill form data on initial load
        if not self.is_submitted():
            self.name_kh.data = original_disease.name_kh
            self.name_eng.data = original_disease.name_eng
            self.disease_type.data = original_disease.disease_type
            self.description.data = original_disease.description
            self.severity_level.data = original_disease.severity_level
            # Note: image field is left empty for editing - user can upload new image if needed
            self.is_active.data = original_disease.is_active
    
    def validate_name_kh(self, field):
        """Ensure Khmer disease name is unique (except for the original)."""
        if field.data == self.original_disease.name_kh:
            return  # Allow same name when editing
        
        existing = db.session.scalar(
            db.select(DiseaseTable).filter(
                DiseaseTable.name_kh == field.data,
                DiseaseTable.id != self.original_disease.id,
            )
        )
        if existing:
            raise ValidationError("This Khmer disease name already exists.")

    def validate_name_eng(self, field):
        """Ensure a provided English disease name is unique (except for the original)."""
        if not field.data or field.data == self.original_disease.name_eng:
            return

        existing = db.session.scalar(
            db.select(DiseaseTable).filter(
                DiseaseTable.name_eng == field.data,
                DiseaseTable.id != self.original_disease.id,
            )
        )
        if existing:
            raise ValidationError("This English disease name already exists.")


# ===================== DISEASE CONFIRM DELETE FORM =====================
class DiseaseConfirmDeleteForm(FlaskForm):
    """Form for confirming disease deletion"""
    submit = SubmitField("Confirm Delete")


# ===================== DISEASE SEARCH/FILTER FORM =====================
class DiseaseSearchForm(FlaskForm):
    """Form for searching and filtering diseases"""
    
    disease_name = StringField(
        "Disease Name (Khmer or English)",
        validators=[Length(max=200)],
        render_kw={"placeholder": "Search by Khmer or English name"}
    )
    
    disease_type = SelectField(
        "Disease Type",
        choices=[("", "All Types")] + DISEASE_TYPE_CHOICES,
        render_kw={"class": "form-control"}
    )
    
    severity_level = SelectField(
        "Severity Level",
        choices=[("", "All Levels")] + SEVERITY_CHOICES,
        render_kw={"class": "form-control"}
    )
    
    submit = SubmitField("Search")