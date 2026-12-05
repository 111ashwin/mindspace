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

## v0.3.0 incremental upgrade
Stop all application workers, back up your database, preserve environment settings, install dependencies and run `alembic upgrade head` before restarting. Migration 0002 adds relational active participant reservations and read receipts; it backfills existing active sessions and rejects duplicate participants. Do not run bootstrap in place of migrations on an existing database. Restore backup on migration failure. Existing JSON records remain authoritative for other domains.

POST /api/v1/chat/{id}/read with {"message_id": 123} marks a high-water read cursor; GET on the same path returns participant-relative cursors. No Redis, typing indicators, full normalization, quotas, or payment changes in this release. PostgreSQL concurrency and migration against production data are not tested. Development only; use synthetic data.

## v0.4.0 incremental UAT release
Adds a durable database-backed matching request queue (explicit retry endpoint, five-minute expiry evaluated on retry), moderated comments, likes, notification read state, mood and assessment history, self-care activity tracking, booking rescheduling and admin user listing. Existing records and migration head are retained. No schema migration is required for these additions. Queue retries are client-driven, not a background worker. Existing generic JSON storage remains. Redis, full normalization, payment/AI providers, presence, subscription quotas, complete RBAC and production safety remain unfinished. Use synthetic data only.

## v0.5.0
Run `alembic upgrade head` before starting. Seven new relational tables coexist with legacy records. New wellness results are nonclinical and separate from legacy check-ins. Wallet amounts are integer paise. Set ENABLE_TEST_PAYMENTS=1 only in isolated local development; admin test-confirm credits simulated funds, never real money. Plus costs 19900 paise for 30 days; free/plus quotas are 3/20 successful matches per UTC day. Existing usage is not backfilled. Set REDIS_URL=redis://localhost:6379/0 and run docker compose up -d redis for heartbeat presence (60 seconds). No live gateway, Redis Pub/Sub, complete RBAC or full normalization yet. Legacy Postman collection remains v0.4; use updated Swagger for new routes. Tests use SQLite and legacy fixture order. Do not deploy publicly.

## v0.6.0 incremental upgrade
Back up the database, install requirements, run `alembic upgrade head` (0004_listener_roles), then run the server. Existing approved listeners with role user are promoted to listener. Moderators can review reports and approve posts/comments. Payment status is owner-only. Subscription cancellation is immediate without refund (development policy); renewal is manual and debits the wallet. No live payments are supported.

Black configuration is included. Black could not be installed in the build environment, so formatting has NOT been executed. On your Mac run `pip install -r requirements-dev.txt`, `python -m black .`, then `python -m black --check .`. Postman requests are templates. Run `PYTHONPATH=. pytest -q` for the SQLite regression suite. Redis, PostgreSQL concurrency, AI, live payments and full normalization remain pending.

## v0.7.0 incremental stabilization
Back up the database, then run `alembic upgrade head` (0005_notifications).
Notifications now use a relational read model with legacy ID preservation and dual writes. Do not run older application versions against this schema concurrently. Admin listing supports offset, limit, role, disabled and search. Presence supports device query parameter and last seen (30-day retention); Redis is required. Black configuration retained; run `python -m black .` locally. Redis, PostgreSQL and Black were not available for verification. Other planned modules remain incomplete.

## v0.8.0 stabilization

Appointment slots now require future timezone-aware ISO 8601 timestamps and reject overlapping intervals. Existing malformed slot timestamps must be corrected before scheduling. Booking creation and cancellation generate notifications. Admin completion requires the slot to have ended; feedback is restricted to completed appointments and one submission per booking. Wellness progress is a nonclinical summary of version 1 results. Admin dashboard returns aggregate entity counts. No schema migration; revision remains 0005_notifications. Existing generic records remain authoritative. Black configuration retained; run `python -m black .` locally. PostgreSQL locking and Redis integration require local verification. Postman collection remains legacy; use updated OpenAPI.

## v0.9.0 — RBAC and Redis/presence only
Stop the API and workers and back up PostgreSQL before upgrading. Keep existing environment variables.
Install requirements and requirements-dev, run `alembic upgrade head` (0006_rbac), then `python bootstrap.py` for a fresh installation only (set ADMIN_PASSWORD and ADMIN_EMAIL). Start Redis with `docker compose up -d redis`, export REDIS_URL=redis://localhost:6379/0, then run `uvicorn app.main:app --reload` and in a separate terminal with the same environment `python -m app.workers.matching`. Use PostgreSQL for concurrent workers. Run `python -m black .` and `python -m black --check .` locally; formatter unavailable in build environment.

RBAC tables: rbac_roles, rbac_permissions, rbac_role_permissions, rbac_user_roles. Existing roles migrated; unknown roles abort migration. Legacy role field is a compatibility primary role; the permission checks use relational assignments. PUT /api/v1/admin/users/{id}/roles accepts {"roles":["user","moderator"]}; admin grants are offline only. GET /api/v1/users/me/roles and GET /api/v1/admin/rbac/roles expose assignments and catalog. Existing single-role PATCH replaces all assignments. Listener approval adds listener role. Permission definitions are seeded, not editable via API.

Presence: POST /api/v1/presence/heartbeat?device=phone, GET /api/v1/presence/me, DELETE /api/v1/presence/devices/phone, GET /api/v1/presence/health. WebSocket /api/v1/ws/presence first frame {"token":"ACCESS_TOKEN"}; receives presence snapshots and refresh hints. Device expiry remains 60 seconds. Explicit disconnect removes device; abrupt disconnect expires via TTL. Redis Pub/Sub is best effort, not durable; reconnect and retrieve authoritative state. Worker scans durable database queue every two seconds under Redis lease; client retry remains supported. Chat transport remains unchanged. Redis and PostgreSQL concurrency not tested in build environment; test locally before deployment. Existing Postman collection retained; Swagger updated.
