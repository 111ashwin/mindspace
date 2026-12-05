from alembic import op
import sqlalchemy as sa
from app.db.chat_models import ActiveParticipant, Receipt

revision = "0002_chat_integrity"
down_revision = "0001_legacy"
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()
    ActiveParticipant.__table__.create(conn, checkfirst=True)
    Receipt.__table__.create(conn, checkfirst=True)
    records = sa.table(
        "records",
        sa.column("id", sa.Integer),
        sa.column("kind", sa.String),
        sa.column("owner", sa.Integer),
        sa.column("data", sa.JSON),
    )
    existing = set(conn.execute(sa.select(ActiveParticipant.user_id)).scalars())
    pending = []
    for r in conn.execute(sa.select(records).where(records.c.kind == "chat")):
        if r.data["status"] == "ACTIVE":
            for uid in (r.owner, r.data["listener"]):
                if uid in existing:
                    raise RuntimeError(
                        "Duplicate active participant: reconcile active chats before migration"
                    )
                existing.add(uid)
                pending.append({"user_id": uid, "chat_id": r.id})
    if pending:
        conn.execute(ActiveParticipant.__table__.insert(), pending)


def downgrade():
    raise RuntimeError("Restore backup instead")
