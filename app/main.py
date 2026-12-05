from fastapi import FastAPI

from app.core.middleware import install
from app.modules import auth, peer, extras, realtime, management

app = FastAPI(title="MindSpace development backend", version="0.2.0")
install(app)
for r in (auth.router, peer.router, extras.router, realtime.router, management.router):
    app.include_router(r, prefix="/api/v1")


@app.get("/health")
def health():
    return {"status": "ok"}
