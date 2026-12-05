from sqlalchemy import select
from fastapi import HTTPException
from .session import Record
from .entities import ENTITIES, User


def rows(s, kind, owner=None):
    model = ENTITIES.get(kind, Record)
    q = select(model)
    if model is Record:
        q = q.where(Record.kind == kind)
    if owner is not None:
        if model is User:
            if owner != 0:
                return []
        else:
            q = q.where(model.owner == owner)
    return list(s.scalars(q.order_by(model.id)))


def add(s, kind, owner, data, key=None):
    model = ENTITIES.get(kind)
    if model is not None:
        # Keep global IDs and existing foreign-key targets, but no duplicate payload.
        identity = Record(kind=kind, owner=0, data={}, key=None)
        s.add(identity)
        s.flush()
        r = model(id=identity.id)
        if model is User:
            r.email = key
        else:
            r.owner = owner
        r.data = data
        s.add(r)
        s.flush()
    else:
        r = Record(kind=kind, owner=owner, data=data, key=key)
        s.add(r)
        s.flush()
    if kind == "user":
        from app.core.permissions import assign, seed
        from app.db.rbac import Role
        if not s.get(Role, "user"):
            seed(s)
        assign(s, r.id, [data["role"]])
    if kind == "notification":
        from app.db.notification import Notification
        s.add(Notification(id=r.id,user_id=owner,category=data["type"],read=bool(data.get("read"))))
    return r


def get(s, kind, id):
    r = s.get(ENTITIES.get(kind, Record), id)
    if not r or r.kind != kind:
        raise HTTPException(404, "Not found")
    return r


def out(r):
    return {"id": r.id, **r.data}


def update(r, **kw):
    r.data = {**r.data, **kw}


def owned(s, kind, id, u):
    r = get(s, kind, id)
    if r.owner != u.id:
        raise HTTPException(403, "Forbidden")
    return r
