"""Core storage and migration regression (isolated SQLite database)."""
import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.exc import IntegrityError

from app.db.entities import ChatMessage, ChatSession, Listener, User
from app.db.session import Record, Session

ROOT = Path(__file__).resolve().parents[1]


def test_normalized_runtime_storage():
    with Session() as s:
        for kind, model in (("user", User), ("listener", Listener), ("chat", ChatSession), ("message", ChatMessage)):
            identities = list(s.scalars(select(Record).where(Record.kind == kind)))
            assert identities
            for identity in identities:
                assert identity.data == {} and identity.key is None and identity.owner == 0
                assert s.get(model, identity.id) is not None
        message = s.scalar(select(ChatMessage))
        assert s.get(ChatSession, message.chat_id)
        assert s.get(User, message.owner)
        with pytest.raises(IntegrityError):
            s.execute(text("INSERT INTO chat_messages (id, owner, chat_id, text) VALUES (999999, 999999, 999999, 'invalid')"))
        s.rollback()


def migrate(env, target, succeeds=True):
    result = subprocess.run([sys.executable, "-m", "alembic", "upgrade", target], cwd=ROOT, env=env, capture_output=True, text=True)
    assert (result.returncode == 0) == succeeds, result.stderr
    return result.stderr


def test_populated_upgrade(tmp_path):
    url = f"sqlite:///{tmp_path / 'legacy.db'}"
    env = {**os.environ, "DATABASE_URL": url, "JWT_SECRET": "test-secret-only-not-for-production-123456", "PYTHONPATH": str(ROOT)}
    migrate(env, "0007_subscription_plans")
    engine = create_engine(url)
    from app.core.security import passwords

    source = [
        dict(id=1, kind="user", owner=0, key="one@example.test", data=dict(alias="One", age=25, role="user", password=passwords.hash("password-123456"), language="en")),
        dict(id=2, kind="user", owner=0, key="two@example.test", data=dict(alias="Two", age=30, role="listener", password=passwords.hash("password-123456"), language="en", disabled=False)),
        dict(id=3, kind="listener", owner=2, key="2", data=dict(approved=True, available=True, language="en", topics=["work", "stress", "work"])),
        dict(id=4, kind="chat", owner=1, key=None, data=dict(listener=2, status="ACTIVE", topics=["stress", "work"])),
        dict(id=5, kind="message", owner=2, key=None, data=dict(chat=4, text="Hello 🌱")),
        dict(id=6, kind="mood", owner=1, key=None, data=dict(mood="neutral")),
        dict(id=7, kind="chat", owner=1, key=None, data=dict(listener=2, status="COMPLETED", topics=["work"])),
    ]
    with engine.begin() as conn:
        conn.execute(Record.__table__.insert(), source)
        conn.execute(text("INSERT INTO rbac_user_roles (user_id, role) VALUES (1, 'user'), (2, 'listener'), (2, 'moderator')"))
        conn.execute(text("INSERT INTO active_participants (user_id, chat_id) VALUES (1, 4), (2, 4)"))
        conn.execute(text("INSERT INTO chat_receipts (chat_id, user_id, message_id) VALUES (4, 1, 5)"))
        conn.execute(text("INSERT INTO wallet_accounts (user_id, balance) VALUES (1, 12345)"))
    migrate(env, "head")
    from sqlalchemy.orm import Session as LocalSession
    from app.db.repository import get
    with LocalSession(engine) as s:
        for row in source:
            entity = get(s, row["kind"], row["id"])
            assert entity.data == row["data"]
            assert entity.owner == row["owner"] and entity.key == row["key"]
            if row["kind"] != "mood":
                assert s.get(Record, row["id"]).data == {}
        assert s.execute(text("SELECT balance FROM wallet_accounts WHERE user_id=1")).scalar_one() == 12345
        assert s.execute(text("SELECT count(*) FROM rbac_user_roles WHERE user_id=2")).scalar_one() == 2
        assert s.execute(text("SELECT message_id FROM chat_receipts WHERE chat_id=4")).scalar_one() == 5
        assert s.execute(text("SELECT count(*) FROM active_participants WHERE chat_id=4")).scalar_one() == 2
    # Start the actual API against the migrated DB, not a new metadata-created DB.
    script = '''
from fastapi.testclient import TestClient
from app.main import app
c = TestClient(app)
r = c.post('/api/v1/auth/login', json={'email':'one@example.test','password':'password-123456'})
assert r.status_code == 200, r.text
h = {'Authorization':'Bearer '+r.json()['access_token']}
assert c.get('/api/v1/chat/4/messages',headers=h).json() == [{'id':5,'text':'Hello 🌱','mine':False}]
assert c.get('/api/v1/chat/4/read',headers=h).json() == [{'mine':True,'message_id':5}]
r = c.post('/api/v1/chat/4/messages',headers=h,json={'text':'After migration'})
assert r.status_code == 200 and r.json()['id'] > 7, r.text
assert c.post('/api/v1/chat/4/end',headers=h).status_code == 200
assert c.get('/api/v1/wallet',headers=h).json()['balance'] == 12345
'''
    result = subprocess.run([sys.executable, "-c", script], env=env, cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    engine.dispose()


def test_invalid_migration_does_not_clear_source(tmp_path):
    url = f"sqlite:///{tmp_path / 'invalid.db'}"
    env = {**os.environ, "DATABASE_URL": url, "JWT_SECRET": "test-secret-only-not-for-production-123456", "PYTHONPATH": str(ROOT)}
    migrate(env, "0007_subscription_plans")
    engine = create_engine(url)
    data = {"chat": 999, "text": "orphan"}
    with engine.begin() as conn:
        conn.execute(Record.__table__.insert().values(id=1, kind="message", owner=999, key=None, data=data))
    assert "invalid sender/chat/key" in migrate(env, "head", succeeds=False)
    with engine.connect() as conn:
        assert conn.execute(select(Record.data).where(Record.id == 1)).scalar_one() == data
        assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0007_subscription_plans"
        assert "users" not in inspect(conn).get_table_names()
    engine.dispose()
