import os

from dotenv import load_dotenv

from app.core.security import passwords
from app.db.repository import add, rows
from app.db.session import Base, engine, Session

Base.metadata.create_all(engine)

load_dotenv()

with Session() as s:
    if not any(r.data["role"] == "admin" for r in rows(s, "user")):
        p = os.environ["ADMIN_PASSWORD"]
        assert len(p) >= 5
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
