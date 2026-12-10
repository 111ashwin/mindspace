from datetime import datetime, timedelta, timezone

from test_flow import c


def test_appointments_and_progress():
    def headers(email, password='password-123456'):
        token = c.post('/api/v1/auth/login', json={'email': email, 'password': password}).json()['access_token']
        return {'Authorization': 'Bearer ' + token}
    admin = headers('admin@example.test', 'admin-password-123')
    user = headers('a@example.test')
    other = headers('c@example.test')
    expert = c.post('/api/v1/admin/experts', headers=admin, json={'name':'Test expert','specialty':'Wellness','verified':True}).json()['id']
    url = f'/api/v1/admin/experts/{expert}/slots'
    start = datetime.now(timezone.utc) + timedelta(days=1)
    payload = {'start':start.isoformat(),'end':(start+timedelta(hours=1)).isoformat()}
    slot = c.post(url, headers=admin, json=payload).json()['id']
    assert c.post(url, headers=admin, json=payload).status_code == 409
    assert c.post(url, headers=admin, json={'start':'bad','end':'bad'}).status_code == 422
    booking = c.post(f'/api/v1/bookings/{slot}', headers=user).json()['id']
    assert c.post(f'/api/v1/bookings/{slot}', headers=other).status_code == 409
    assert c.post(f'/api/v1/admin/bookings/{booking}/complete', headers=admin).status_code == 409
    assert c.post(f'/api/v1/bookings/{booking}/feedback', headers=user, json={'rating':5}).status_code == 409
    assert c.post(f'/api/v1/bookings/{booking}/cancel', headers=other).status_code == 403
    assert c.post(f'/api/v1/bookings/{booking}/cancel', headers=user).status_code == 200
    assert c.post(f'/api/v1/bookings/{slot}', headers=other).status_code == 200
    assert c.get('/api/v1/wellness/progress', headers=user).json()['count'] >= 1
    assert c.get('/api/v1/admin/dashboard', headers=user).status_code == 403
    assert c.get('/api/v1/admin/dashboard', headers=admin).json()['expert'] >= 1
