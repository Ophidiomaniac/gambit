"""Create the single-user owner account."""
from alembic import op
import sqlalchemy as sa

revision = "0001_owner"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("owners",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("username", sa.String(32), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(256), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False))


def downgrade():
    op.drop_table("owners")
