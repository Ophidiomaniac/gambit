"""Keep the preceding move for puzzle boards."""
from alembic import op
import sqlalchemy as sa

revision = "a87c6042f1d9"
down_revision = "91a4d02e7b61"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("general_puzzles", sa.Column("last_uci", sa.String(5), nullable=True))


def downgrade():
    op.drop_column("general_puzzles", "last_uci")
