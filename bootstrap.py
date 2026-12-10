import os
from app.db.session import engine,Session
from sqlalchemy import text
from app.db.repository import add,rows
from app.core.security import passwords
with engine.connect() as connection:
    revision = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one_or_none()
    if revision != "0008_core_entities":
        raise RuntimeError("Run alembic upgrade head before bootstrap")
from app.services.plans import seed_plans
with Session() as s:
    seed_plans(s)
    if not any(r.data['role']=='admin' for r in rows(s,'user')):
        p=os.environ['ADMIN_PASSWORD'];assert len(p)>=12
        add(s,'user',0,{'alias':'Admin','role':'admin','age':18,'language':'en','password':passwords.hash(p)},os.environ.get('ADMIN_EMAIL','admin@example.test').lower())
    s.commit()
