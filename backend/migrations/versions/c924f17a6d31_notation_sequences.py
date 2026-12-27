"""Track notation sequence progress and successful solves per position."""
from alembic import op
import sqlalchemy as sa
import hashlib

revision = "c924f17a6d31"
down_revision = "b713e84d9c20"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("notation_attempts", sa.Column("pool_key", sa.String(64), nullable=True))
    op.add_column("notation_attempts", sa.Column("ply", sa.Integer(), nullable=False, server_default="0"))
    table = sa.table("notation_attempts", sa.column("id", sa.Integer()),
                     sa.column("exercise", sa.JSON()), sa.column("pool_key", sa.String(64)))
    connection = op.get_bind()
    for row in connection.execute(sa.select(table.c.id, table.c.exercise)).mappings():
        ex = row["exercise"]
        marker = "square|" + ex["prompt"] if ex["kind"] == "square" else "moves"
        key = hashlib.sha256(("|".join(ex["fen"].split()[:4]) + "|" + marker).encode()).hexdigest()
        connection.execute(table.update().where(table.c.id == row["id"]).values(pool_key=key))
    op.alter_column("notation_attempts", "pool_key", existing_type=sa.String(64), nullable=False)
    op.create_index("ix_notation_attempts_pool_key", "notation_attempts", ["pool_key"])


def downgrade():
    op.drop_index("ix_notation_attempts_pool_key", table_name="notation_attempts")
    op.drop_column("notation_attempts", "ply")
    op.drop_column("notation_attempts", "pool_key")
