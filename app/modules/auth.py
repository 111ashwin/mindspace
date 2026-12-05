from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.db.session import db, Record
from app.db.repository import add, rows
from app.core.security import passwords, token, decode, current

router = APIRouter(prefix="/auth")


class Register(BaseModel):
    email: str = Field(
        min_length=5, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    )
    password: str = Field(min_length=12, max_length=128)
    age: int = Field(ge=18, le=120)
    alias: str = Field(min_length=2, max_length=40)


class Login(BaseModel):
    email: str
    password: str = Field(max_length=128)


class Refresh(BaseModel):
    refresh_token: str


def issue(s, u):
    t = token(u.id, "refresh")
    add(s, "refresh", u.id, {}, decode(t, "refresh")["jti"])
    s.commit()
    return {
        "access_token": token(u.id, "access"),
        "refresh_token": t,
        "token_type": "bearer",
    }


@router.post("/register", status_code=201)
def register(p: Register, s=Depends(db)):
    try:
        u = add(
            s,
            "user",
            0,
            {
                "alias": p.alias,
                "age": p.age,
                "role": "user",
                "password": passwords.hash(p.password),
                "language": "en",
            },
            p.email.lower(),
        )
        return issue(s, u)
    except IntegrityError:
        raise HTTPException(409, "Account exists")


@router.post("/login")
def login(p: Login, s=Depends(db)):
    u = s.scalar(
        select(Record).where(Record.kind == "user", Record.key == p.email.lower())
    )
    try:
        if (
            not u
            or u.data.get("disabled")
            or not passwords.verify(u.data["password"], p.password)
        ):
            raise ValueError()
    except Exception:
        raise HTTPException(401, "Invalid credentials")
    return issue(s, u)


@router.post("/refresh")
def refresh(p: Refresh, s=Depends(db)):
    d = decode(p.refresh_token, "refresh")
    r = s.scalar(
        select(Record)
        .where(Record.kind == "refresh", Record.key == d["jti"])
        .with_for_update()
    )
    u = s.get(Record, int(d["sub"]))
    if not r or not u or u.data.get("disabled"):
        raise HTTPException(401, "Invalid session")
    s.delete(r)
    return issue(s, u)


@router.post("/logout")
def logout(p: Refresh, u=Depends(current), s=Depends(db)):
    d = decode(p.refresh_token, "refresh")
    for r in rows(s, "refresh", u.id):
        if r.key == d["jti"]:
            s.delete(r)
    s.commit()
    return {"ok": True}
