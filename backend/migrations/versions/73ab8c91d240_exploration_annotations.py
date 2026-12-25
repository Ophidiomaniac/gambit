"""Store coaching annotations with saved variations."""
from alembic import op
import sqlalchemy as sa

revision = "73ab8c91d240"
down_revision = "25441271d514"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("study_lines", sa.Column("annotations", sa.JSON(), nullable=True))


def downgrade():
    op.drop_column("study_lines", "annotations")
