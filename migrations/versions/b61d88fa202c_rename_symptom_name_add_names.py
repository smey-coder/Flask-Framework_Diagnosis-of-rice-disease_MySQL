"""Rename the symptom name column and add optional English names.

Revision ID: b61d88fa202c
Revises: 9e75b2a1c640
Create Date: 2026-12-02
"""
from alembic import op
import sqlalchemy as sa


revision = "b61d88fa202c"
down_revision = "9e75b2a1c640"
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column(
        "tbl_symptoms",
        "symptom_name",
        new_column_name="name_kh",
        existing_type=sa.String(length=200),
        existing_nullable=False,
    )
    op.add_column(
        "tbl_symptoms",
        sa.Column("name_eng", sa.String(length=200), nullable=True),
    )
    with op.batch_alter_table("tbl_symptoms") as batch_op:
        batch_op.create_unique_constraint("uq_tbl_symptoms_name_eng", ["name_eng"])


def downgrade():
    with op.batch_alter_table("tbl_symptoms") as batch_op:
        batch_op.drop_constraint("uq_tbl_symptoms_name_eng", type_="unique")
    op.drop_column("tbl_symptoms", "name_eng")
    op.alter_column(
        "tbl_symptoms",
        "name_kh",
        new_column_name="symptom_name",
        existing_type=sa.String(length=200),
        existing_nullable=False,
    )
