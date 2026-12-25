"""Keep rejected puzzle moves and retry scoring across sessions."""
from alembic import op
import sqlalchemy as sa

revision = "d32a101beb11"
down_revision = "c80215e26a4f"
branch_labels = None
depends_on = None


def upgrade():
    for name in ("had_wrong_move", "wrong_after_hint"):
        op.add_column("general_puzzle_attempts", sa.Column(
            name, sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("general_puzzle_attempts", sa.Column("off_line_uci", sa.String(5), nullable=True))


def downgrade():
    for name in ("off_line_uci", "wrong_after_hint", "had_wrong_move"):
        op.drop_column("general_puzzle_attempts", name)
