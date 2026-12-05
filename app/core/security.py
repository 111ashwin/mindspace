import os, time, secrets, jwt
from argon2 import PasswordHasher
from fastapi import HTTPException, Depends
from fastapi.security import HTTPBearer
from sqlalchemy import select
from app.db.session import db, Record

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
    u = s.get(Record, int(p["sub"]))
    if not u or u.kind != "user" or u.data.get("disabled"):
        raise HTTPException(401, "Account unavailable")
    return u


def admin(u=Depends(current)):
    if u.data["role"] != "admin":
        raise HTTPException(403, "Admin required")
    return u
