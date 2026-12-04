from flask_wtf import FlaskForm
from wtforms import BooleanField, FloatField, IntegerField, SubmitField, SelectField, StringField, TextAreaField
from wtforms.validators import DataRequired, InputRequired, Length, NumberRange, Optional
from flask_wtf.file import FileField, FileAllowed, FileRequired
from extensions import db
from app.models.diseases import DiseaseTable

TREATMENT_TYPE = [
    ("Cultural / វិធានការកសិកម្ម", "Cultural / វិធានការកសិកម្ម"),
    ("Chemical / វិធានការប្រើសារធាតុគីមី", "Chemical / វិធានការប្រើសារធាតុគីមី"),
    ("Biological / វិធានការជីវសាស្ត្រ", "Biological / វិធានការជីវសាស្ត្រ"),
    ("Physical / វិធានការរូបវន្ត", "Physical / វិធានការរូបវន្ត"),
    ("Preventive / វិធានការបង្កា", "Preventive / វិធានការបង្ការ"),
    ("Integrated / ការគ្រប់គ្រងចម្រុះ", "Integrated / ការគ្រប់គ្រងចម្រុះ"),
]

def disease_choices():
    diseases = db.session.scalars(db.select(DiseaseTable).order_by(DiseaseTable.id)).all()
    return [(d.id, f"{d.name_kh} - {d.name_eng}" if d.name_eng else d.name_kh) for d in diseases]

class TreatmentCreateForm(FlaskForm):
    disease_id = SelectField("Disease", coerce=int, validators=[DataRequired()])
    treatment_type = SelectField(
        "Treatment",
        validators=[DataRequired()],
        choices=TREATMENT_TYPE,
        render_kw={"class": "form-control"}
    )
    # Fields ថ្មីសម្រាប់ Hybrid Expert System & Safety
    min_cf = FloatField(
        "Minimum CF (%)",
        validators=[
            InputRequired(),
            NumberRange(min=0.0, max=100.0, message="Minimum CF must be between 0 and 100.")
        ],
        default=0.0,
        render_kw={"class": "form-control", "step": "0.1", "placeholder": "e.g., 30.0"}
    )
    
    active_ingredient = StringField(
        "Active Ingredient (For Chemical)",
        validators=[Optional(), Length(max=150)],
        render_kw={"class": "form-control", "placeholder": "e.g., Tricyclazole"}
    )
    
    phi_days = IntegerField(
        "PHI Days (Pre-Harvest Interval)",
        validators=[Optional(), NumberRange(min=0, max=365)],
        render_kw={"class": "form-control", "placeholder": "Days before harvest"}
    )
    
    safety_precautions = TextAreaField(
        "Safety Precautions",
        render_kw={"class": "form-control", "rows": 3, "placeholder": "Safety guidelines for farmers..."}
    )
    description = TextAreaField("Description", render_kw={"class": "form-control", "rows": 3})
    method = StringField(
        "Method",
        validators=[Length(max=255)],
        render_kw={"placeholder": "Short description (Optional)"},
    )
    priority = IntegerField(
        "Prioirty/អទិភាព",
        validators=[
            DataRequired(),
            NumberRange(
                min=1,
                max=10,
                message="Priority must be between 1 and 10."
            )
        ],
        default=1,
        render_kw={
            "class": "form-control",
            "min": 1,
            "max": 10,
            "placeholder" : "1 = Highest recommendation"
        }
    )
    image = FileField("Image", validators=[
        FileRequired("Image is required."),
        FileAllowed(["jpg", "jpeg", "png"], "Only images are allowed.")
    ])
    is_active = BooleanField("Active", default=True)
    submit = SubmitField("Submit")

class TreatmentEditForm(FlaskForm):
    disease_id = SelectField("Disease", coerce=int, validators=[DataRequired()])
    treatment_type = SelectField(
        "Treatment Type",
        validators=[DataRequired()],
        choices=TREATMENT_TYPE,
        render_kw={"class": "form-control"}
    )
    # Fields ថ្មីសម្រាប់ Edit Form
    min_cf = FloatField(
        "Minimum CF (%)",
        validators=[
            InputRequired(),
            NumberRange(min=0.0, max=100.0, message="Minimum CF must be between 0 and 100.")
        ],
        default=0.0,
        render_kw={"class": "form-control", "step": "0.1"}
    )
    
    active_ingredient = StringField(
        "Active Ingredient",
        validators=[Optional(), Length(max=150)],
        render_kw={"class": "form-control"}
    )
    
    phi_days = IntegerField(
        "PHI Days",
        validators=[Optional(), NumberRange(min=0, max=365)],
        render_kw={"class": "form-control"}
    )
    
    safety_precautions = TextAreaField(
        "Safety Precautions",
        render_kw={"class": "form-control", "rows": 3}
    )

    description = TextAreaField("Description", render_kw={"class": "form-control", "rows": 3})
    
    priority = IntegerField(
            "Prioirty/អទិភាព",
            validators=[
                DataRequired(),
                NumberRange(
                    min=1,
                    max=10,
                    message="Priority must be between 1 and 10."
                )
            ],
            default=1,
            render_kw={
                "class": "form-control",
                "min": 1,
                "max": 10,
                "placeholder" : "1 = Highest recommendation"
            }
    )
    method = StringField(
        "Treatment Method",
        validators=[Length(max=255)],
        render_kw={"placeholder": "Short description (Optional)"},
    )
    image = FileField("Image", validators=[
        FileAllowed(["jpg", "jpeg", "png"], "Only images are allowed.")
    ])
    is_active = BooleanField("Active", default=True)
    submit = SubmitField("Update")

class TreatmentConfirmDeleteForm(FlaskForm):
    submit = SubmitField("Delete")
