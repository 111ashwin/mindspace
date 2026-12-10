from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.core.permissions import require
from app.core.security import current
from app.db.business import Assessment
from app.db.repository import add, out, owned, rows, update
from app.db.session import Record, db
from app.services.appointments import lock_record
from app.services.business import now

router = APIRouter()


class Feedback(BaseModel):
    rating: int = Field(ge=1, le=5)


@router.post('/admin/bookings/{id}/complete')
def complete_booking(id: int, u=Depends(require('manage_users')), s=Depends(db)):
    booking = lock_record(s, 'booking', id)
    if booking.data['status'] != 'BOOKED':
        raise HTTPException(409, 'Booking inactive')
    from app.services.appointments import timestamp
    from app.db.repository import get
    if timestamp(get(s, 'slot', booking.data['slot']).data['end']) > now():
        raise HTTPException(409, 'Appointment has not ended')
    update(booking, status='COMPLETED')
    add(s, 'notification', booking.owner, {'type': 'BOOKING_COMPLETED', 'read': False})
    s.commit()
    return out(booking)


@router.post('/bookings/{id}/feedback')
def booking_feedback(id: int, p: Feedback, u=Depends(current), s=Depends(db)):
    booking = owned(s, 'booking', id, u)
    s.refresh(booking, with_for_update=True)
    if booking.data['status'] != 'COMPLETED':
        raise HTTPException(409, 'Appointment not completed')
    if any(r.data['booking_id'] == id for r in rows(s, 'booking_feedback', u.id)):
        raise HTTPException(409, 'Feedback already submitted')
    result = add(s, 'booking_feedback', u.id, {'booking_id': id, 'rating': p.rating}, str(id))
    s.commit()
    return out(result)


@router.get('/wellness/progress')
def progress(limit: int = Query(30, ge=1, le=100), u=Depends(current), s=Depends(db)):
    results = list(s.scalars(select(Assessment).where(Assessment.user_id == u.id).order_by(Assessment.id.desc()).limit(limit)))
    return {'clinical': False, 'questionnaire_version': 1, 'count': len(results), 'average_score': round(sum(r.score for r in results) / len(results), 2) if results else None, 'results': [{'score': r.score, 'created_at': r.created_at} for r in reversed(results)]}


@router.get('/admin/dashboard')
def dashboard(u=Depends(require('manage_users')), s=Depends(db)):
    counts = dict(s.execute(select(Record.kind, func.count()).group_by(Record.kind)).all())
    return {kind: counts.get(kind, 0) for kind in ('user', 'listener', 'expert', 'booking', 'report', 'chat')}
