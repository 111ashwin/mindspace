from test_flow import c


def test_release6():
    token = c.post(
        "/api/v1/auth/login",
        json={"email": "a@example.test", "password": "password-123456"},
    ).json()["access_token"]
    h = {"Authorization": "Bearer " + token}
    assert c.get("/api/v1/payments/orders/999999", headers=h).status_code == 404
    assert c.post("/api/v1/subscriptions/renew", headers=h).status_code == 409
    assert c.post("/api/v1/subscriptions/cancel", headers=h).json()["plan"] == "free"
    assert c.get("/api/v1/subscriptions/me", headers=h).json()["plan"] == "free"
