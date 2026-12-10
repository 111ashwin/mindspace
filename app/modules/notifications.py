from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, update
from app.core.security import current
from app.db.session import db, Record
from app.db.notification import Notification

router = APIRouter()


def serialize(row):
    return {'id': row.id, 'type': row.category, 'read': row.read}


@router.get('/notifications')
def listing(offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100), unread: bool = False, category: str | None = None, u=Depends(current), s=Depends(db)):
    q = select(Notification).where(Notification.user_id == u.id)
    if unread:
        q = q.where(Notification.read.is_(False))
    if category:
        q = q.where(Notification.category == category)
    return [serialize(r) for r in s.scalars(q.order_by(Notification.id.desc()).offset(offset).limit(limit))]


@router.get('/notifications/unread-count')
def count(u=Depends(current), s=Depends(db)):
    return {'count': s.scalar(select(func.count()).select_from(Notification).where(Notification.user_id == u.id, Notification.read.is_(False)))}


def mark(s, row):
    row.read = True
    legacy = s.get(Record, row.id)
    if legacy:
        legacy.data = {**legacy.data, 'read': True}


@router.patch('/notifications/{id}/read')
def read(id: int, u=Depends(current), s=Depends(db)):
    row = s.get(Notification, id)
    if not row or row.user_id != u.id:
        raise HTTPException(404, 'Notification not found')
    mark(s, row)
    s.commit()
    return serialize(row)


@router.post('/notifications/read-all')
def read_all(u=Depends(current), s=Depends(db)):
    for row in s.scalars(select(Notification).where(Notification.user_id == u.id, Notification.read.is_(False))):
        mark(s, row)
    s.commit()
    return {'ok': True}
