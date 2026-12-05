from alembic import op
from sqlalchemy import select
from app.db.session import Record
from app.db.notification import Notification

revision = '0005_notifications'
down_revision = '0004_listener_roles'


def upgrade():
    conn = op.get_bind()
    table = Notification.__table__
    table.create(conn, checkfirst=True)
    for row in conn.execute(select(Record.__table__).where(Record.kind == 'notification')).mappings():
        conn.execute(table.insert().values(id=row['id'], user_id=row['owner'], category=row['data']['type'], read=bool(row['data'].get('read'))))


def downgrade():
    raise RuntimeError('Restore backup instead')
