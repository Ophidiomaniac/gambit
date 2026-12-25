"""Store general puzzles and rated attempts."""
from alembic import op
import sqlalchemy as sa

revision = "91a4d02e7b61"
down_revision = "73ab8c91d240"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("general_puzzles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("fingerprint", sa.String(64), nullable=False, unique=True),
        sa.Column("fen", sa.String(128), nullable=False),
        sa.Column("solution", sa.JSON(), nullable=False),
        sa.Column("themes", sa.JSON(), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False))
    op.create_index("ix_general_puzzles_rating", "general_puzzles", ["rating"])
    op.create_table("general_puzzle_attempts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("puzzle_id", sa.Integer(), sa.ForeignKey("general_puzzles.id"), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("ply", sa.Integer(), nullable=False),
        sa.Column("calibration", sa.Boolean(), nullable=False),
        sa.Column("rating_before", sa.Integer(), nullable=False),
        sa.Column("rating_after", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("finished_at", sa.DateTime(), nullable=True))
    op.create_index("ix_general_puzzle_attempts_puzzle_id", "general_puzzle_attempts", ["puzzle_id"])
    op.create_index("ix_general_puzzle_attempts_status", "general_puzzle_attempts", ["status"])


def downgrade():
    op.drop_table("general_puzzle_attempts")
    op.drop_table("general_puzzles")
