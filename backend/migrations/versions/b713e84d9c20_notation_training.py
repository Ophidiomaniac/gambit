"""Add independent notation training attempts."""
from alembic import op
import sqlalchemy as sa

revision = "b713e84d9c20"
down_revision = "ef6329b0a271"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("notation_attempts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("exercise", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("rating_before", sa.Integer(), nullable=False),
        sa.Column("rating_after", sa.Integer(), nullable=True),
        sa.Column("time_limit", sa.Integer(), nullable=True),
        sa.Column("elapsed_ms", sa.Integer(), nullable=True),
        sa.Column("repeat_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("finished_at", sa.DateTime(), nullable=True))
    op.create_index("ix_notation_attempts_fingerprint", "notation_attempts", ["fingerprint"])
    op.create_index("ix_notation_attempts_status", "notation_attempts", ["status"])


def downgrade():
    op.drop_table("notation_attempts")
