from test_flow import c, test_flow as seed


def test_advanced():
    seed()

    def h(email, p="password-123456"):
        return {
            "Authorization": "Bearer "
            + c.post("/api/v1/auth/login", json={"email": email, "password": p}).json()[
                "access_token"
            ]
        }

    a = h("a@example.test")
    b = h("b@example.test")
    admin = h("admin@example.test", "admin-password-123")
    q = c.post("/api/v1/matching/queue", headers=a, json={"topics": ["work"]}).json()
    assert q["status"] == "SEARCHING"
    assert c.get(f"/api/v1/matching/queue/{q['id']}", headers=b).status_code == 403
    assert (
        c.post(f"/api/v1/matching/queue/{q['id']}/retry", headers=a).json()["status"]
        == "MATCHED"
    )
    p = c.post("/api/v1/community/posts", headers=a, json={"text": "Test post"}).json()[
        "id"
    ]
    assert c.post(f"/api/v1/admin/posts/{p}/approve", headers=admin).status_code == 200
    comment = c.post(
        f"/api/v1/community/posts/{p}/comments",
        headers=b,
        json={"text": "Test comment"},
    ).json()["id"]
    assert c.get(f"/api/v1/community/posts/{p}/comments", headers=a).json() == []
    assert (
        c.post(f"/api/v1/admin/comments/{comment}/approve", headers=admin).status_code
        == 200
    )
    assert len(c.get(f"/api/v1/community/posts/{p}/comments", headers=a).json()) == 1
    assert c.put(f"/api/v1/community/posts/{p}/like", headers=b).json()["liked"]
    assert (
        c.post("/api/v1/self-care/activities/journal/complete", headers=a).status_code
        == 200
    )
    assert len(c.get("/api/v1/self-care/history", headers=a).json()) == 1
    assert c.get("/api/v1/admin/users", headers=a).status_code == 403
