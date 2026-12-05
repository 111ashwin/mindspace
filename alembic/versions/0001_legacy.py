from alembic import op
import sqlalchemy as sa

revision = "0001_legacy"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    if "records" not in sa.inspect(op.get_bind()).get_table_names():
        op.create_table(
            "records",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("kind", sa.String(40), nullable=False),
            sa.Column("owner", sa.Integer(), nullable=False),
            sa.Column("key", sa.String(255)),
            sa.Column("data", sa.JSON(), nullable=False),
            sa.UniqueConstraint("kind", "key"),
        )
        op.create_index("ix_records_kind", "records", ["kind"])
        op.create_index("ix_records_owner", "records", ["owner"])


def downgrade():
    raise RuntimeError("Destructive downgrade disabled; restore backup instead")
