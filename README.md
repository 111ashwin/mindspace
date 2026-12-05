# MindSpace backend v0.1
Development prototype only. Use synthetic data, not real wellness conversations.

## Run on macOS
```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export JWT_SECRET=$(openssl rand -hex 32)
export ADMIN_PASSWORD='LocalAdminPassword123!'
# Optional PostgreSQL (otherwise SQLite):
docker compose up -d
export DATABASE_URL='postgresql+psycopg://mindspace:localdev@localhost:5434/mindspace'
python bootstrap.py
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000/docs. Login with admin@example.test and ADMIN_PASSWORD. Copy access_token into Swagger Authorize (no Bearer prefix). Register two adult test users. As second user apply for listener with topics ["work"] and language "en". As admin approve returned listener ID. As listener set available true. As first user request matching with same topics and language. Use returned session ID to send messages, read, end and rate. Switch tokens to test each role.

Run `PYTHONPATH=. pytest -q` from backend directory. Tests use a separate local SQLite database. PostgreSQL integration has not been tested.

## Limitations
Generic JSON record persistence is a temporary simplification, not the previously proposed normalized schema. No Alembic migrations, Redis, WebSocket, quotas, real payment, AI, push, expert login, account deletion, full RBAC, crisis triage, encryption at rest or production moderation. HTTP chat only. Admin approval is manual and not credential verification. Slots are unvalidated strings; use synthetic data. Matching is immediate, not queued. Favorite flag is recorded with feedback only. Wallet and subscriptions are read-only placeholders. No public deployment until security, concurrency, privacy and clinical safety reviews. Access tokens remain valid until expiration after logout. No rate limiting. Do not use real user data.

## v0.2 incremental upgrade
Back up your database before replacing code. Keep your existing DATABASE_URL and JWT_SECRET. Run `pip install -r requirements.txt`, then `alembic upgrade head`, then `uvicorn app.main:app --reload`. The baseline migration preserves existing records; it does not normalize them. For a new database run bootstrap.py after migration. Postman collection contains endpoint templates; fill request bodies and path variables using Swagger. WebSocket `/api/v1/ws/chat/{id}`: first frame `{"token":"ACCESS_TOKEN"}`, then `{"type":"message","text":"Hello"}`. Server sends history snapshots and acknowledgements. Polling every second is a development transport, not Redis pub/sub. No typing/read receipts yet. Tests use SQLite and synthetic data only. Do not deploy publicly. Redis queue, normalized schema, complete RBAC, payment and AI remain pending. Existing local edits are not included. 
