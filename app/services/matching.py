from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.db.chat_models import ActiveParticipant
from app.db.session import Record
from app.db.repository import rows, add

TOPICS = ["relationships", "work", "family", "studies", "stress", "loneliness", "other"]


def blocked(s, a, b):
    return any(
        (r.owner == a and r.data["peer"] == b) or (r.owner == b and r.data["peer"] == a)
        for r in rows(s, "block")
    )


def allocate(s, u, p, commit=True):
    if not set(p.topics) <= set(TOPICS):
        raise HTTPException(422, "Unknown topic")
    # Serialize allocation in PostgreSQL; SQLite is for single-process development only.
    s.execute(
        select(Record)
        .where(Record.kind == "user")
        .order_by(Record.id)
        .with_for_update()
    ).all()
    if any(
        r.data["status"] == "ACTIVE" and u.id in (r.owner, r.data["listener"])
        for r in rows(s, "chat")
    ):
        raise HTTPException(409, "Active chat exists")
    busy = {
        x
        for r in rows(s, "chat")
        if r.data["status"] == "ACTIVE"
        for x in (r.owner, r.data["listener"])
    }
    candidates = [
        r
        for r in rows(s, "listener")
        if r.owner != u.id
        and r.owner not in busy
        and r.data["approved"]
        and r.data["available"]
        and r.data["language"] == p.language
        and not blocked(s, u.id, r.owner)
        and not s.get(Record, r.owner).data.get("disabled")
        and s.get(Record, r.owner).data.get("role") in ("listener", "admin")
    ]
    candidates = [r for r in candidates if set(r.data["topics"]) & set(p.topics)]
    if not candidates:
        return {"status": "NO_MATCH", "session_id": None}
    r = max(candidates, key=lambda r: len(set(r.data["topics"]) & set(p.topics)))
    try:
        from app.services.business import consume

        consume(s, u.id)
        c = add(
            s,
            "chat",
            u.id,
            {"listener": r.owner, "status": "ACTIVE", "topics": p.topics},
        )
        s.add_all(
            [ActiveParticipant(user_id=uid, chat_id=c.id) for uid in (u.id, r.owner)]
        )
        if commit:
            s.commit()
        else:
            s.flush()
    except IntegrityError:
        s.rollback()
        raise HTTPException(409, "Participant already allocated; retry matching")
    return {"status": "MATCHED", "session_id": c.id}
