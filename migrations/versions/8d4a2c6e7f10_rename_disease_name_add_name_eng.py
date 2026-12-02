"""Rename the disease name column and add its English name.

Revision ID: 8d4a2c6e7f10
Revises: cb23d0f9a4e5
Create Date: 2026-12-02
"""
from alembic import op
import sqlalchemy as sa


revision = "8d4a2c6e7f10"
down_revision = "cb23d0f9a4e5"
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column(
        "tbl_diseases",
        "disease_name",
        new_column_name="name_kh",
        existing_type=sa.String(length=200),
        existing_nullable=False,
    )
    op.add_column(
        "tbl_diseases",
        sa.Column("name_eng", sa.String(length=200), nullable=True),
    )


def downgrade():
    op.drop_column("tbl_diseases", "name_eng")
    op.alter_column(
        "tbl_diseases",
        "name_kh",
        new_column_name="disease_name",
        existing_type=sa.String(length=200),
        existing_nullable=False,
    )
