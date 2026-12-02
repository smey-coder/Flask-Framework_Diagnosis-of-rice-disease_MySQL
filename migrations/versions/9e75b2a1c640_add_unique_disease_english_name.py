"""Add uniqueness for optional English disease names.

Revision ID: 9e75b2a1c640
Revises: 8d4a2c6e7f10
Create Date: 2026-12-02
"""
from alembic import op


revision = "9e75b2a1c640"
down_revision = "8d4a2c6e7f10"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("tbl_diseases") as batch_op:
        batch_op.create_unique_constraint("uq_tbl_diseases_name_eng", ["name_eng"])


def downgrade():
    with op.batch_alter_table("tbl_diseases") as batch_op:
        batch_op.drop_constraint("uq_tbl_diseases_name_eng", type_="unique")
