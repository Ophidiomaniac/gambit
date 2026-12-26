"""Allow retiring generated puzzles while keeping attempt history intact."""
from alembic import op
import sqlalchemy as sa

revision = "ef6329b0a271"
down_revision = "d32a101beb11"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("general_puzzles", sa.Column(
        "active", sa.Boolean(), server_default=sa.true(), nullable=False))
    op.create_index("ix_general_puzzles_active", "general_puzzles", ["active"])


def downgrade():
    op.drop_index("ix_general_puzzles_active", table_name="general_puzzles")
    op.drop_column("general_puzzles", "active")
