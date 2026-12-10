from test_flow import c, Session, add


def test_notification_lifecycle():
    token = c.post('/api/v1/auth/login', json={'email':'a@example.test','password':'password-123456'}).json()['access_token']
    h = {'Authorization': 'Bearer '+token}
    from app.db.repository import rows
    with Session() as s:
        uid = next(r.id for r in rows(s,'user') if r.key == 'a@example.test')
        n = add(s,'notification',uid,{'type':'TEST','read':False})
        nid = n.id
        s.commit()
    assert c.get('/api/v1/notifications?category=TEST&unread=true',headers=h).json()[0]['id'] == nid
    assert c.patch(f'/api/v1/notifications/{nid}/read',headers=h).json()['read'] is True
    assert c.get('/api/v1/notifications?category=TEST&unread=true',headers=h).json() == []
