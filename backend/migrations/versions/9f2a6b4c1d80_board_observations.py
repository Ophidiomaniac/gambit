"""Persist prepared board observations for review moves."""
from alembic import op
import sqlalchemy as sa

revision = "9f2a6b4c1d80"
down_revision = "f22b3c4d5e6f"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("board_observations",
        sa.Column("analysis_id", sa.Integer(), sa.ForeignKey("game_analyses.id"), primary_key=True),
        sa.Column("ply", sa.Integer(), primary_key=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False))


def downgrade():
    op.drop_table("board_observations")
