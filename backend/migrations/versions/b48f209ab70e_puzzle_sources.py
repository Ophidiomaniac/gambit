"""Keep attribution and quality metadata for puzzle imports."""
from alembic import op
import sqlalchemy as sa

revision = "b48f209ab70e"
down_revision = "a87c6042f1d9"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("general_puzzles", sa.Column("source", sa.String(16), server_default="generated", nullable=False))
    op.add_column("general_puzzles", sa.Column("source_id", sa.String(64), nullable=True))
    op.add_column("general_puzzles", sa.Column("rating_deviation", sa.Integer(), nullable=True))
    op.add_column("general_puzzles", sa.Column("popularity", sa.Integer(), nullable=True))
    op.add_column("general_puzzles", sa.Column("plays", sa.Integer(), nullable=True))
    op.add_column("general_puzzles", sa.Column("game_url", sa.String(256), nullable=True))


def downgrade():
    for column in ("game_url", "plays", "popularity", "rating_deviation", "source_id", "source"):
        op.drop_column("general_puzzles", column)
