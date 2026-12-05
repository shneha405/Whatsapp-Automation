import asyncio
import logging
from datetime import date, datetime
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException, Header, Query, BackgroundTasks
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.config import settings
from app.db import init_db, SessionLocal, Message, Conversation, ConfirmedStay
from app.integrations import whatsapp
from app.services import claude

log = logging.getLogger("offscript")

@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield

app = FastAPI(title="OFFSCRIPT API", version="0.2.0", lifespan=lifespan)

@app.get("/health")
def health():
    return {"status": "ok", "service": "offscript-api"}

@app.get("/webhooks/whatsapp")
def verify_whatsapp_webhook(
    mode: str | None = Query(None, alias="hub.mode"),
    token: str | None = Query(None, alias="hub.verify_token"),
    challenge: str | None = Query(None, alias="hub.challenge"),
):
    if mode == "subscribe" and settings.whatsapp_verify_token and token == settings.whatsapp_verify_token:
        return PlainTextResponse(challenge or "")
    raise HTTPException(status_code=403, detail="Webhook verification failed")

def _save(phone: str, role: str, content: str, wa_id: str | None = None) -> bool:
    with SessionLocal() as s:
        s.add(Message(phone=phone, role=role, content=content, wa_message_id=wa_id))
        try:
            s.commit()
            return True
        except IntegrityError:  # duplicate webhook delivery
            s.rollback()
            return False

def _takeover(phone: str) -> bool:
    with SessionLocal() as s:
        c = s.get(Conversation, phone)
        return bool(c and c.human_takeover)

def _set_takeover(phone: str, value: bool):
    with SessionLocal() as s:
        c = s.get(Conversation, phone) or Conversation(phone=phone)
        c.human_takeover, c.updated_at = value, datetime.utcnow()
        s.merge(c)
        s.commit()

async def _handle(phone: str, wa_id: str):
    try:
        await whatsapp.mark_read(wa_id)
        if _takeover(phone):
            return
        text, ctx = await asyncio.to_thread(claude.respond, phone)
        if text:
            _save(phone, "assistant", text)
            await whatsapp.send_text(phone, text)
        for url, caption in ctx.outbound_images:
            await whatsapp.send_image(phone, url, caption or None)
        if ctx.escalation is not None:
            _set_takeover(phone, True)
            await whatsapp.send_text(settings.staff_whatsapp_number,
                f"Escalation from +{phone}: {ctx.escalation}")
    except Exception:
        log.exception("failed handling message from %s", phone)
        try:
            await whatsapp.send_text(phone, "Give us a moment, our team will get back to you shortly.")
            await whatsapp.send_text(settings.staff_whatsapp_number, f"Bot error for +{phone}. Please reply manually.")
        except Exception:
            pass

@app.post("/webhooks/whatsapp")
async def receive_whatsapp_webhook(request: Request, background: BackgroundTasks,
                                   x_hub_signature_256: str | None = Header(None)):
    raw = await request.body()
    if not whatsapp.verify_signature(raw, x_hub_signature_256):
        raise HTTPException(status_code=403, detail="Invalid signature")
    payload = await request.json()
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            for m in change.get("value", {}).get("messages", []):
                phone, wa_id = m.get("from"), m.get("id")
                if m.get("type") == "text":
                    body = m["text"]["body"]
                else:
                    body = f"[guest sent a {m.get('type')} message that the bot cannot read]"
                if phone and wa_id and _save(phone, "user", body, wa_id):
                    background.add_task(_handle, phone, wa_id)
    return {"received": True}

# ---- Staff admin endpoints (header X-Admin-Secret = APP_SECRET) ----
def _admin(secret: str | None):
    if settings.app_secret == "development-only-change-me" and settings.app_env != "development":
        raise HTTPException(500, "Set APP_SECRET")
    if secret != settings.app_secret:
        raise HTTPException(403, "Forbidden")

class StayIn(BaseModel):
    phone: str
    property_code: str
    guest_name: str | None = None
    check_in: date
    check_out: date
    guest_form_done: bool = False

@app.post("/admin/confirmed-stays")
def add_stay(stay: StayIn, x_admin_secret: str | None = Header(None)):
    _admin(x_admin_secret)
    with SessionLocal() as s:
        s.add(ConfirmedStay(**stay.model_dump()))
        s.commit()
    return {"ok": True}

@app.post("/admin/conversations/{phone}/takeover")
def takeover(phone: str, enabled: bool = True, x_admin_secret: str | None = Header(None)):
    _admin(x_admin_secret)
    _set_takeover(phone, enabled)
    return {"phone": phone, "human_takeover": enabled}
