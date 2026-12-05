from test_flow import c


def test_business(monkeypatch):
    monkeypatch.setenv("ENABLE_TEST_PAYMENTS", "1")

    def h(email, p="password-123456"):
        return {
            "Authorization": "Bearer "
            + c.post("/api/v1/auth/login", json={"email": email, "password": p}).json()[
                "access_token"
            ]
        }

    a = h("a@example.test")
    admin = h("admin@example.test", "admin-password-123")
    assert (
        c.post(
            "/api/v1/wellness/results",
            headers=a,
            json={"mood": 3, "rest": 4, "connection": 2},
        ).json()["score"]
        == 9
    )
    assert c.get("/api/v1/wellness/results", headers=a).json()
    order = c.post("/api/v1/payments/orders", headers=a, json={"amount": 20000}).json()[
        "id"
    ]
    url = f"/api/v1/admin/payments/{order}/test-confirm"
    assert c.post(url, headers=a).status_code == 403
    assert c.post(url, headers=admin).status_code == 200
    assert c.post(url, headers=admin).status_code == 200
    assert c.get("/api/v1/wallet", headers=a).json()["balance"] == 20000
    assert c.post("/api/v1/subscriptions/plus", headers=a).status_code == 200
    assert c.get("/api/v1/wallet", headers=a).json()["balance"] == 100
    assert c.get("/api/v1/subscriptions/me", headers=a).json()["limit"] == 20
