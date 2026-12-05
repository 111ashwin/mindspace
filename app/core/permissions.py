from fastapi import Depends, HTTPException

from app.core.security import current

ROLES = {
    "user": {"self"},
    "listener": {"self", "listen"},
    "expert": {"self", "consult"},
    "moderator": {"self", "moderate"},
    "admin": {"self", "listen", "consult", "moderate", "manage_users", "test_payments"},
}


def require(permission):
    def check(u=Depends(current)):
        if permission not in ROLES.get(u.data.get("role"), set()):
            raise HTTPException(403, "Permission denied")
        return u

    return check
