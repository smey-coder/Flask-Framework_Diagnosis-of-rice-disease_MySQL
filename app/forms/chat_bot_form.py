from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, IntegerField, BooleanField, SubmitField
from wtforms.validators import DataRequired, Optional, Length, NumberRange


class ChatbotForm(FlaskForm):
    intent_key = StringField(
        "Intent Key",
        validators=[DataRequired(message="សូមបញ្ចូល Intent Key"), Length(max=50)],
    )
    icon = StringField(
        "Bootstrap Icon",
        default="bi-chat-dots-fill",
        validators=[Optional(), Length(max=60)],
    )
    display_order = IntegerField(
        "Display Order",
        default=0,
        validators=[Optional(), NumberRange(min=0, max=9999)],
    )
    show_in_quick = BooleanField("Show in Quick Buttons", default=True)
    is_active = BooleanField("Active", default=True)

    # Khmer Fields
    title_kh = StringField(
        "Title (Khmer)",
        validators=[DataRequired(message="សូមបញ្ចូលចំណងជើងជាភាសាខ្មែរ"), Length(max=255)],
    )
    quick_label_kh = StringField(
        "Quick Label (Khmer)",
        validators=[Optional(), Length(max=100)],
    )
    keywords_kh = StringField(
        "Keywords (Khmer)",
        validators=[Optional()],
    )
    intro_kh = TextAreaField("Intro (Khmer)", validators=[Optional()])
    steps_kh = TextAreaField("Steps (Khmer)", validators=[Optional()])
    note_kh = TextAreaField("Note (Khmer)", validators=[Optional()])

    # English Fields
    title_en = StringField(
        "Title (English)",
        validators=[DataRequired(message="Please enter an English title"), Length(max=255)],
    )
    quick_label_en = StringField(
        "Quick Label (English)",
        validators=[Optional(), Length(max=100)],
    )
    keywords_en = StringField(
        "Keywords (English)",
        validators=[Optional()],
    )
    intro_en = TextAreaField("Intro (English)", validators=[Optional()])
    steps_en = TextAreaField("Steps (English)", validators=[Optional()])
    note_en = TextAreaField("Note (English)", validators=[Optional()])

    submit = SubmitField("Save")