from fastapi import FastAPI

from app.modules import auth, peer, extras

app = FastAPI(title="MindSpace development backend", version="0.1.0")
for r in (auth.router, peer.router, extras.router):
    app.include_router(r, prefix="/api/v1")


@app.get("/health")
def health():
    return {"status": "ok"}
