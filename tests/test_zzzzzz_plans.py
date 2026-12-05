from test_flow import c
from app.db.session import Session
from app.db.subscription_plan import SubscriptionPlan


def test_database_plans():
    with Session() as s:
        free = s.get(SubscriptionPlan, "free")
        original = free.daily_chats
        free.daily_chats = 7
        s.commit()
    try:
        response = c.get('/api/v1/subscriptions/plans')
        assert response.status_code == 200
        assert next(p for p in response.json() if p['id'] == 'free')['daily_chats'] == 7
        token = c.post('/api/v1/auth/login', json={'email':'c@example.test','password':'password-123456'}).json()['access_token']
        assert c.get('/api/v1/subscriptions/me', headers={'Authorization':f'Bearer {token}'}).json()['limit'] == 7
    finally:
        with Session() as s:
            s.get(SubscriptionPlan, 'free').daily_chats = original
            s.commit()
