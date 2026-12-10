from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.db.repository import add, get, rows, update
from app.db.session import Record


def timestamp(value: str) -> datetime:
    try:
        result = datetime.fromisoformat(value)
        if result.tzinfo is None:
            raise ValueError()
        return result.astimezone(timezone.utc)
    except (ValueError, TypeError):
        raise HTTPException(422, "Use an ISO 8601 timestamp with timezone")


def lock_record(s, kind, identifier):
    record = get(s, kind, identifier)
    s.refresh(record, with_for_update=True)
    return record


def create_slot(s, expert_id, start, end):
    lock_record(s, "expert", expert_id)
    start, end = timestamp(start), timestamp(end)
    if start <= datetime.now(timezone.utc) or end <= start:
        raise HTTPException(422, "Slot must be a future positive interval")
    for slot in rows(s, "slot", expert_id):
        if start < timestamp(slot.data["end"]) and end > timestamp(slot.data["start"]):
            raise HTTPException(409, "Overlapping slot")
    return add(s, "slot", expert_id, {"start": start.isoformat(), "end": end.isoformat()})


def available_slot(s, slot_id, booking_id=None):
    slot = lock_record(s, "slot", slot_id)
    if not get(s, "expert", slot.owner).data["verified"]:
        raise HTTPException(409, "Expert unavailable")
    if timestamp(slot.data["start"]) <= datetime.now(timezone.utc):
        raise HTTPException(409, "Slot has started")
    if any(b.id != booking_id and b.data["slot"] == slot_id and b.data["status"] == "BOOKED" for b in rows(s, "booking")):
        raise HTTPException(409, "Slot unavailable")
    return slot


def commit_booking(s):
    try:
        s.commit()
    except IntegrityError:
        s.rollback()
        raise HTTPException(409, "Slot unavailable")
