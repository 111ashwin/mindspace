from fastapi.testclient import TestClient
from app.main import app
from app.db.session import Session
from app.db.entities import User
from sqlalchemy import select


def test_multiple_roles_and_revocation():
    c = TestClient(app)
    def login(email, password):
        token = c.post('/api/v1/auth/login', json={'email': email, 'password': password}).json()['access_token']
        return {'Authorization': 'Bearer ' + token}
    admin = login('admin@example.test', 'admin-password-123')
    user = login('c@example.test', 'password-123456')
    with Session() as s:
        uid = s.scalar(select(User.id).where(User.email == 'c@example.test'))
    path = f'/api/v1/admin/users/{uid}/roles'
    assert c.put(path, headers=user, json={'roles':['admin']}).status_code == 403
    assert c.put(path, headers=admin, json={'roles':['admin']}).status_code == 403
    assert c.put(path, headers=admin, json={'roles':['user','moderator']}).status_code == 200
    assert 'moderate' in c.get('/api/v1/users/me/permissions', headers=user).json()
    assert c.get('/api/v1/admin/reports', headers=user).status_code == 200
    assert c.put(path, headers=admin, json={'roles':['user']}).status_code == 200
    assert c.get('/api/v1/admin/reports', headers=user).status_code == 403
