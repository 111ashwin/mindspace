from fastapi import Depends, HTTPException
from sqlalchemy import select, delete
from app.core.security import current
from app.db.session import db
from app.db.rbac import Role, Permission, RolePermission, UserRole

ROLES = {
    "user": {"self"},
    "listener": {"self", "listen"},
    "expert": {"self", "consult"},
    "moderator": {"self", "moderate"},
    "admin": {"self", "listen", "consult", "moderate", "manage_users", "test_payments", "admin"},
}


def seed(s):
    for name in ROLES:
        if not s.get(Role, name):
            s.add(Role(name=name))
    for name in set.union(*ROLES.values()):
        if not s.get(Permission, name):
            s.add(Permission(name=name))
    s.flush()
    for role, permissions in ROLES.items():
        for permission in permissions:
            if not s.get(RolePermission, (role, permission)):
                s.add(RolePermission(role=role, permission=permission))
    s.flush()


def roles_for(s, uid):
    return set(s.scalars(select(UserRole.role).where(UserRole.user_id == uid)))


def permissions_for(s, uid):
    return set(s.scalars(select(RolePermission.permission).join(UserRole, UserRole.role == RolePermission.role).where(UserRole.user_id == uid)))


def assign(s, uid, roles):
    s.execute(delete(UserRole).where(UserRole.user_id == uid))
    s.add_all(UserRole(user_id=uid, role=role) for role in set(roles))
    s.flush()


def require(permission):
    def check(u=Depends(current), s=Depends(db)):
        if permission not in permissions_for(s, u.id):
            raise HTTPException(403, "Permission denied")
        return u
    return check
