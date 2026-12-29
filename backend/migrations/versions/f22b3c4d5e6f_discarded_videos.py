"""Persist permanently dismissed video IDs."""
from alembic import op
import sqlalchemy as sa

revision = "f22b3c4d5e6f"
down_revision = "e11a2b3c4d5e"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("discarded_videos",
        sa.Column("video_id", sa.String(11), primary_key=True),
        sa.Column("discarded_at", sa.DateTime(), nullable=False))


def downgrade():
    op.drop_table("discarded_videos")
