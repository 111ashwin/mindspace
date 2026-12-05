from alembic import op
from sqlalchemy import select, update
from app.db.session import Record

revision = "0004_listener_roles"
down_revision = "0003_business"


def upgrade():
    conn = op.get_bind()
    table = Record.__table__
    listeners = conn.execute(select(table).where(table.c.kind == "listener")).mappings()
    for listener in list(listeners):
        if not listener["data"].get("approved"):
            continue
        user = (
            conn.execute(
                select(table).where(
                    table.c.id == listener["owner"], table.c.kind == "user"
                )
            )
            .mappings()
            .first()
        )
        if user and user["data"].get("role") == "user":
            conn.execute(
                update(table)
                .where(table.c.id == user["id"])
                .values(data={**user["data"], "role": "listener"})
            )


def downgrade():
    raise RuntimeError("Restore backup to reverse role migration")
