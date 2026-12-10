"""Move core payloads into relational tables, keeping global identity IDs."""
from alembic import op
from sqlalchemy import select, update

from app.db.entities import User, Listener, ListenerTopic, ChatSession, ChatTopic, ChatMessage
from app.db.session import Record
from app.db.chat_models import ActiveParticipant, Receipt

revision = "0008_core_entities"
down_revision = "0007_subscription_plans"
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()
    # SQLite legacy transaction mode otherwise commits DDL outside a transaction.
    if conn.dialect.name == "sqlite" and not conn.connection.driver_connection.in_transaction:
        conn.exec_driver_sql("BEGIN")
    records = Record.__table__
    models = (User, Listener, ListenerTopic, ChatSession, ChatTopic, ChatMessage)
    # Do not silently reuse partially created tables from a failed migration.
    for model in models:
        model.__table__.create(conn)
    users = set()
    chats = {}
    messages = {}
    active = {}
    for kind in ("user", "listener", "chat", "message"):
        source = conn.execute(select(records).where(records.c.kind == kind)).mappings()
        for row in source:
            uid, owner, data = row["id"], row["owner"], row["data"]
            def check(condition, reason):
                if not condition:
                    raise RuntimeError(f"Core migration: {kind} {uid}: {reason}")
            check(isinstance(data, dict), "invalid payload")
            if kind == "user":
                check(set(data) <= {"alias", "role", "password", "age", "language", "disabled"}, "unknown fields")
                check(bool(row["key"]) and owner == 0, "invalid identity")
                conn.execute(User.__table__.insert().values(id=uid, email=row["key"], alias=data["alias"], role=data["role"], password_hash=data["password"], age=data.get("age"), language=data.get("language"), disabled=data.get("disabled")))
                users.add(uid)
            elif kind == "listener":
                check(set(data) == {"language", "approved", "available", "topics"}, "unknown or missing fields")
                check(owner in users and row["key"] == str(owner), "invalid listener owner/key")
                conn.execute(Listener.__table__.insert().values(id=uid, owner=owner, language=data["language"], approved=data["approved"], available=data["available"]))
                check(isinstance(data["topics"], list), "invalid topics")
                for pos, topic in enumerate(data["topics"]):
                    conn.execute(ListenerTopic.__table__.insert().values(listener_id=uid, position=pos, topic=topic))
            elif kind == "chat":
                check(set(data) == {"listener", "status", "topics"}, "unknown or missing fields")
                listener = data["listener"]
                check(owner in users and listener in users and owner != listener and row["key"] is None, "invalid participants/key")
                check(data["status"] in ("ACTIVE", "COMPLETED"), "invalid status")
                conn.execute(ChatSession.__table__.insert().values(id=uid, owner=owner, listener_id=listener, status=data["status"]))
                check(isinstance(data["topics"], list), "invalid topics")
                for pos, topic in enumerate(data["topics"]):
                    conn.execute(ChatTopic.__table__.insert().values(chat_id=uid, position=pos, topic=topic))
                chats[uid] = (owner, listener)
                if data["status"] == "ACTIVE":
                    for participant in chats[uid]:
                        check(participant not in active, "duplicate active participant")
                        active[participant] = uid
            else:
                check(set(data) == {"chat", "text"}, "unknown or missing fields")
                chat = data["chat"]
                check(chat in chats and owner in chats[chat] and row["key"] is None, "invalid sender/chat/key")
                conn.execute(ChatMessage.__table__.insert().values(id=uid, owner=owner, chat_id=chat, text=data["text"]))
                messages[uid] = chat
    reservations = dict(conn.execute(select(ActiveParticipant.user_id, ActiveParticipant.chat_id)).all())
    if reservations != active:
        raise RuntimeError("Core migration: active participant reservations disagree with sessions")
    for receipt in conn.execute(select(Receipt.__table__)).mappings():
        if receipt["user_id"] not in chats.get(receipt["chat_id"], ()) or messages.get(receipt["message_id"]) != receipt["chat_id"]:
            raise RuntimeError("Core migration: invalid read receipt")
    # Clear only after all rows and dependent references were validated.
    conn.execute(update(records).where(records.c.kind.in_(("user", "listener", "chat", "message"))).values(data={}, owner=0, key=None))


def downgrade():
    raise RuntimeError("Restore the pre-upgrade database backup instead")
