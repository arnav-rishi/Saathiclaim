"""Saathi Claim FastAPI app.

Run (dev):  uvicorn app.main:app --reload --ws-max-size 65536
Run (prod): see Dockerfile (proxy headers on, single worker because sessions are in-memory).
"""
from __future__ import annotations

import hmac
import logging
import uuid

from fastapi import FastAPI, HTTPException, Request, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import security, store
from .config import ROOT, settings
from .nlu.langdetect import LANG_NAMES
from .session import CallSession

logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
for h in logging.getLogger().handlers:
    h.addFilter(security.RedactingFilter())
log = logging.getLogger("claimvoice")

if settings.secret_key in ("", "change-me"):
    log.warning("SECRET_KEY is not set; using an insecure development key. Set SECRET_KEY before deploying.")

app = FastAPI(title="Saathi Claim", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(security.SecurityHeaders)
if settings.allowed_origins:
    app.add_middleware(CORSMiddleware, allow_origins=settings.allowed_origins, allow_methods=["GET", "POST"],
                       allow_headers=["Authorization", "Content-Type"], allow_credentials=False)

STATIC = ROOT / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/adjuster", include_in_schema=False)
async def adjuster_page() -> FileResponse:
    return FileResponse(STATIC / "adjuster.html")


@app.get("/claim", include_in_schema=False)
async def claim_page() -> FileResponse:
    return FileResponse(STATIC / "claim.html")


@app.get("/healthz")
async def healthz() -> dict:
    return {"ok": True}


@app.get("/api/config")
async def config() -> dict:
    return {"live": settings.live_ai, "languages": LANG_NAMES}


@app.post("/api/session")
async def new_session(request: Request) -> JSONResponse:
    ip = security.client_ip(request)
    if not security.session_limiter.allow(ip):
        raise HTTPException(status_code=429, detail="too many sessions")
    claim_id = str(uuid.uuid4())
    return JSONResponse({"token": security.make_token(claim_id), "claim_id": claim_id, "live": settings.live_ai})


def _authorized_for(request: Request, claim_id: str) -> bool:
    admin = request.headers.get("x-admin-token", "")
    if settings.admin_token and admin and hmac.compare_digest(admin, settings.admin_token):
        return True
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return security.verify_token(auth[7:].strip()) == claim_id
    return False


@app.get("/api/claims/{claim_id}")
async def get_claim(claim_id: str, request: Request) -> JSONResponse:
    if not security.api_limiter.allow(security.client_ip(request)):
        raise HTTPException(status_code=429)
    try:
        uuid.UUID(claim_id)
    except ValueError:
        raise HTTPException(status_code=404)
    if not _authorized_for(request, claim_id):
        raise HTTPException(status_code=403)
    c = store.get(claim_id)
    if not c:
        raise HTTPException(status_code=404)
    return JSONResponse(c)


@app.get("/api/admin/claims")
async def admin_claims(request: Request) -> JSONResponse:
    admin = request.headers.get("x-admin-token", "")
    if not (settings.admin_token and admin and hmac.compare_digest(admin, settings.admin_token)):
        raise HTTPException(status_code=403)
    rows = []
    for c in store.recent(200):
        m = c.get("meta", {})
        rows.append({
            "claim_id": c["claim_id"], "reference": c["claim_id"].split("-")[0].upper(), "status": c["status"],
            "language": c["language"], "policy": c["policy_number"]["value"], "policy_confirmed": c["policy_number"]["confirmed"],
            "vehicle": c["vehicle_number"]["value"], "vehicle_confirmed": c["vehicle_number"]["confirmed"],
            "when": m.get("incident_datetime_display", ""), "location": c["location"]["value"],
            "parts": c["damaged_parts"]["value"], "third_party": c["third_party"], "injury": c["injury"],
            "policy_registry": m.get("policy_registry_match"), "vehicle_registry": m.get("vehicle_registry_match"),
            "corrections": sum(1 for f in (m.get("id_trace") or {}).values() for e in f if e.get("step") == "correction"),
            "guardrail_rewrites": m.get("guardrail_rewrites", 0), "created_at": m.get("created_at"), "completed_at": m.get("completed_at"),
            "turns": len(c.get("transcript", [])),
        })
    return JSONResponse(rows)


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket) -> None:
    origin = ws.headers.get("origin")
    host = ws.headers.get("x-forwarded-host") or ws.headers.get("host")
    token = ws.query_params.get("token", "")
    claim_id = security.verify_token(token)
    ip = security.client_ip(ws)
    if not security.origin_allowed(origin, host) or not claim_id:
        await ws.close(code=1008)
        return
    if security.active_ws[ip] >= security.MAX_WS_PER_IP:
        await ws.close(code=1013)
        return
    if store.get(claim_id) is not None:
        await ws.close(code=1008)  # token already used for a finished/ongoing call
        return
    security.active_ws[ip] += 1
    try:
        await ws.accept()
        await CallSession(ws, claim_id).run()
    finally:
        security.active_ws[ip] -= 1
        if security.active_ws[ip] <= 0:
            security.active_ws.pop(ip, None)
