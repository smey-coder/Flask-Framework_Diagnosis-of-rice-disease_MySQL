"""Add symptom references to user notifications."""
from alembic import op
import sqlalchemy as sa


revision = "4c8721e9a6b0"
down_revision = "b61d88fa202c"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("user_notification") as batch_op:
        batch_op.add_column(sa.Column("symptom_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_user_notification_symptom_id_tbl_symptoms",
            "tbl_symptoms",
            ["symptom_id"],
            ["id"],
        )


def downgrade():
    with op.batch_alter_table("user_notification") as batch_op:
        batch_op.drop_constraint(
            "fk_user_notification_symptom_id_tbl_symptoms",
            type_="foreignkey",
        )
        batch_op.drop_column("symptom_id")
