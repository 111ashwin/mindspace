from fastapi import FastAPI

from app.core.middleware import install
from app.modules import auth, peer, extras, realtime, management, receipts, advanced, business

app = FastAPI(title="MindSpace development backend", version="0.5.0")
install(app)
for r in (
    auth.router,
    peer.router,
    extras.router,
    realtime.router,
    management.router,
    receipts.router,
    advanced.router,
    business.router,
):
    app.include_router(r, prefix="/api/v1")


@app.get("/health")
def health():
    return {"status": "ok"}
