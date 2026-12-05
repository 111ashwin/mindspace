import os

os.environ["JWT_SECRET"] = "test-secret-only-not-for-production-123456"
os.environ["DATABASE_URL"] = "sqlite:///./test_mindspace.db"
from app.db.session import Base, engine, Session
from app.db.repository import add
from app.core.security import passwords
from app.main import app
from fastapi.testclient import TestClient

c = TestClient(app)


def test_flow():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with Session() as s:
        add(
            s,
            "user",
            0,
            {
                "role": "admin",
                "password": passwords.hash("admin-password-123"),
                "alias": "admin",
            },
            "admin@example.test",
        )
        s.commit()

    def headers(t):
        return {"Authorization": "Bearer " + t["access_token"]}

    def register(email):
        r = c.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "password-123456",
                "age": 25,
                "alias": "Anonymous",
            },
        )
        assert r.status_code == 201, r.text
        return headers(r.json())

    a = register("a@example.test")
    b = register("b@example.test")
    other = register("c@example.test")
    admin = headers(
        c.post(
            "/api/v1/auth/login",
            json={"email": "admin@example.test", "password": "admin-password-123"},
        ).json()
    )
    p = {"topics": ["work"], "language": "en"}
    l = c.post("/api/v1/listeners/apply", json=p, headers=b).json()["id"]
    assert c.post(f"/api/v1/admin/listeners/{l}/approve", headers=a).status_code == 403
    assert (
        c.post(f"/api/v1/admin/listeners/{l}/approve", headers=admin).status_code == 200
    )
    assert (
        c.patch(
            "/api/v1/listeners/availability", json={"available": True}, headers=b
        ).status_code
        == 200
    )
    id = c.post("/api/v1/matching/request", json=p, headers=a).json()["session_id"]
    assert (
        c.post(
            f"/api/v1/chat/{id}/messages", json={"text": "Hello"}, headers=a
        ).status_code
        == 200
    )
    assert c.get(f"/api/v1/chat/{id}/messages", headers=b).json()[0]["mine"] == False
    assert c.get(f"/api/v1/chat/{id}/messages", headers=other).status_code == 403
    assert c.post(f"/api/v1/chat/{id}/end", headers=b).status_code == 200
    assert (
        c.post(f"/api/v1/chat/{id}/feedback", json={"rating": 5}, headers=a).status_code
        == 200
    )


def test_realtime():
    def login(email):
        return c.post(
            "/api/v1/auth/login", json={"email": email, "password": "password-123456"}
        ).json()["access_token"]

    a = login("a@example.test")
    b = login("b@example.test")
    h = {"Authorization": "Bearer " + a}
    sid = c.post(
        "/api/v1/matching/request",
        json={"topics": ["work"], "language": "en"},
        headers=h,
    ).json()["session_id"]
    with c.websocket_connect(f"/api/v1/ws/chat/{sid}") as ws:
        ws.send_json({"token": a})
        assert ws.receive_json()["type"] == "messages"
        ws.send_json({"type": "message", "text": "WebSocket test"})
        assert ws.receive_json()["type"] == "ack"
    assert (
        c.get(
            f"/api/v1/chat/{sid}/messages", headers={"Authorization": "Bearer " + b}
        ).json()[0]["text"]
        == "WebSocket test"
    )
    assert c.get("/health").headers["X-Request-ID"]


def test_receipts_and_capacity():
    def headers(email):
        t = c.post(
            "/api/v1/auth/login", json={"email": email, "password": "password-123456"}
        ).json()["access_token"]
        return {"Authorization": "Bearer " + t}

    a, b, other = [headers(x + "@example.test") for x in ("a", "b", "c")]
    sid = c.get("/api/v1/chat/sessions", headers=a).json()[-1]["id"]
    mid = c.get(f"/api/v1/chat/{sid}/messages", headers=b).json()[-1]["id"]
    assert (
        c.post(
            f"/api/v1/chat/{sid}/read", headers=other, json={"message_id": mid}
        ).status_code
        == 403
    )
    assert (
        c.post(f"/api/v1/chat/{sid}/read", headers=b, json={"message_id": mid}).json()[
            "message_id"
        ]
        == mid
    )
    assert c.get(f"/api/v1/chat/{sid}/read", headers=a).json() == [
        {"mine": False, "message_id": mid}
    ]
    assert (
        c.post(
            "/api/v1/matching/request", headers=other, json={"topics": ["work"]}
        ).json()["status"]
        == "NO_MATCH"
    )
    assert c.post(f"/api/v1/chat/{sid}/end", headers=a).status_code == 200
    assert (
        c.post(
            "/api/v1/matching/request", headers=other, json={"topics": ["work"]}
        ).json()["status"]
        == "MATCHED"
    )
