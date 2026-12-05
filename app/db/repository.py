from sqlalchemy import select
from fastapi import HTTPException
from .session import Record
def rows(s,kind,owner=None):
    q=select(Record).where(Record.kind==kind)
    if owner is not None:q=q.where(Record.owner==owner)
    return list(s.scalars(q.order_by(Record.id)))
def add(s,kind,owner,data,key=None):
    r=Record(kind=kind,owner=owner,data=data,key=key);s.add(r);s.flush()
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
def get(s,kind,id):
    r=s.get(Record,id)
    if not r or r.kind!=kind:raise HTTPException(404,'Not found')
    return r
def out(r):return {'id':r.id,**r.data}
def update(r,**kw):r.data={**r.data,**kw}
def owned(s,kind,id,u):
    r=get(s,kind,id)
    if r.owner!=u.id:raise HTTPException(403,'Forbidden')
    return r
