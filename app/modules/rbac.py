from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from app.core.permissions import require, roles_for, assign, ROLES
from app.core.security import current
from app.db.session import db
from app.db.repository import get, update
from app.db.rbac import RolePermission
from app.db.business import Audit
from app.services.business import now, lock

router = APIRouter()


class Roles(BaseModel):
    roles: list[str] = Field(min_length=1, max_length=5)


@router.get("/users/me/roles")
def my_roles(u=Depends(current), s=Depends(db)):
    return sorted(roles_for(s, u.id))


@router.get("/admin/rbac/roles")
def catalog(u=Depends(require("manage_users")), s=Depends(db)):
    return {role: list(s.scalars(select(RolePermission.permission).where(RolePermission.role == role))) for role in ROLES}


@router.put("/admin/users/{id}/roles")
def change_roles(id: int, p: Roles, u=Depends(require("manage_users")), s=Depends(db)):
    target = get(s, "user", id)
    lock(s, id)
    s.refresh(target, with_for_update=True)
    if id == u.id or "admin" in roles_for(s, id) or "admin" in p.roles:
        raise HTTPException(403, "Protected administrator")
    if not set(p.roles) <= ROLES.keys():
        raise HTTPException(422, "Unknown role")
    assign(s, id, p.roles)
    update(target, role=p.roles[0])
    s.add(Audit(actor=u.id, target=id, action="roles:" + ",".join(sorted(set(p.roles))), created_at=now().isoformat()))
    s.commit()
    return sorted(roles_for(s, id))
