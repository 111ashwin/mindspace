from datetime import datetime, timedelta
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.core.security import current
from app.db.business import Payment, Subscription
from app.db.session import db
from app.services.business import lock, move, now, plan

from app.services.plans import get_plan

router = APIRouter()


@router.get('/payments/orders/{id}')
def payment_status(id: int, u=Depends(current), s=Depends(db)):
    order = s.get(Payment, id)
    if not order or order.user_id != u.id:
        raise HTTPException(404, 'Order not found')
    return {'id': order.id, 'amount': order.amount, 'status': order.status}


@router.post('/subscriptions/cancel')
def cancel_subscription(u=Depends(current), s=Depends(db)):
    lock(s, u.id)
    subscription = s.get(Subscription, u.id)
    if subscription and plan(s, u.id) == 'plus':
        subscription.expires = now().isoformat()
    s.commit()
    return {'plan': 'free', 'refund': False}


@router.post('/subscriptions/renew')
def renew_subscription(u=Depends(current), s=Depends(db)):
    lock(s, u.id)
    subscription = s.get(Subscription, u.id)
    if not subscription or plan(s, u.id) != 'plus':
        raise HTTPException(409, 'Active Plus subscription required')
    config = get_plan(s, 'plus')
    move(s, u.id, -config.price, f'renewal:{uuid4()}')
    subscription.expires = (datetime.fromisoformat(subscription.expires) + timedelta(days=config.duration_days)).isoformat()
    s.commit()
    return {'plan': 'plus', 'expires': subscription.expires}
