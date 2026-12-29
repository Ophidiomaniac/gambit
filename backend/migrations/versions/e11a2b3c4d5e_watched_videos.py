"""Persist watched video markers."""
from alembic import op
import sqlalchemy as sa

revision = "e11a2b3c4d5e"
down_revision = "c924f17a6d31"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("watched_videos",
        sa.Column("video_id", sa.String(11), primary_key=True),
        sa.Column("watched_at", sa.DateTime(), nullable=False))


def downgrade():
    op.drop_table("watched_videos")
