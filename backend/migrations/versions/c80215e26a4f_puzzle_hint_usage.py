"""Remember whether a general puzzle hint was used."""
from alembic import op
import sqlalchemy as sa

revision = "c80215e26a4f"
down_revision = "b48f209ab70e"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("general_puzzle_attempts", sa.Column(
        "hint_used", sa.Boolean(), server_default=sa.false(), nullable=False))


def downgrade():
    op.drop_column("general_puzzle_attempts", "hint_used")
