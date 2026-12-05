import os
from app.db.session import Base, engine, Session
from app.db.repository import add, rows
from app.core.security import passwords

Base.metadata.create_all(engine)
with Session() as s:
    if not any(r.data["role"] == "admin" for r in rows(s, "user")):
        p = os.environ["ADMIN_PASSWORD"]
        assert len(p) >= 12
        add(
            s,
            "user",
            0,
            {
                "alias": "Admin",
                "role": "admin",
                "age": 18,
                "language": "en",
                "password": passwords.hash(p),
            },
            os.environ.get("ADMIN_EMAIL", "admin@example.test").lower(),
        )
        s.commit()
