import jwt
import os
import secrets
import time

from argon2 import PasswordHasher
from dotenv import load_dotenv
from fastapi import HTTPException, Depends
from fastapi.security import HTTPBearer

from app.db.entities import User

load_dotenv()
from app.db.session import db

secret = os.environ.get("JWT_SECRET")
if not secret or len(secret) < 32:
    raise RuntimeError("Set JWT_SECRET to at least 32 characters")
passwords = PasswordHasher()
bearer = HTTPBearer()


def token(uid, kind):
    return jwt.encode(
        {
            "sub": str(uid),
            "typ": kind,
            "exp": int(time.time()) + (900 if kind == "access" else 604800),
            "jti": secrets.token_hex(16),
        },
        secret,
        algorithm="HS256",
    )


def decode(t, kind):
    try:
        p = jwt.decode(
            t,
            secret,
            algorithms=["HS256"],
            options={"require": ["exp", "sub", "jti", "typ"]},
        )
        if p["typ"] != kind:
            raise ValueError()
        return p
    except Exception:
        raise HTTPException(401, "Invalid token")


def current(t=Depends(bearer), s=Depends(db)):
    p = decode(t.credentials, "access")
    u = s.get(User, int(p["sub"]))
    if not u or u.kind != "user" or u.data.get("disabled"):
        raise HTTPException(401, "Account unavailable")
    from app.core.permissions import permissions_for

    if "self" not in permissions_for(s, u.id):
        raise HTTPException(403, "Permission denied")
    return u


def admin(u=Depends(current), s=Depends(db)):
    from app.core.permissions import permissions_for

    if "admin" not in permissions_for(s, u.id):
        raise HTTPException(403, "Admin required")
    return u
