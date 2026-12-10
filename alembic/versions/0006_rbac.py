from alembic import op
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.db.session import Record
from app.db.rbac import Role, Permission, RolePermission, UserRole
from app.core.permissions import seed, assign, ROLES

revision = "0006_rbac"
down_revision = "0005_notifications"


def upgrade():
    conn = op.get_bind()
    for model in (Role, Permission, RolePermission, UserRole):
        model.__table__.create(conn, checkfirst=True)
    with Session(bind=conn) as s:
        seed(s)
        for user in s.scalars(select(Record).where(Record.kind == "user")):
            role = user.data.get("role")
            if role not in ROLES:
                raise RuntimeError(f"Unknown legacy role for user {user.id}")
            assign(s, user.id, [role])
        s.flush()


def downgrade():
    raise RuntimeError("Restore backup instead")
