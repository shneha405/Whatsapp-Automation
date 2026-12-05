import hashlib
import hmac
import httpx
from app.config import settings

def _url() -> str:
    return f"https://graph.facebook.com/{settings.whatsapp_graph_version}/{settings.whatsapp_phone_number_id}/messages"

def _headers() -> dict:
    return {"Authorization": f"Bearer {settings.whatsapp_access_token}"}

def _check():
    if not settings.whatsapp_access_token or not settings.whatsapp_phone_number_id:
        raise RuntimeError("WhatsApp Cloud API credentials are not configured.")

def verify_signature(raw_body: bytes, signature_header: str | None) -> bool:
    if not settings.whatsapp_app_secret or not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = hmac.new(settings.whatsapp_app_secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header.removeprefix("sha256="))

async def _post(payload: dict) -> dict:
    _check()
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.post(_url(), headers=_headers(), json=payload)
        r.raise_for_status()
        return r.json()

async def send_text(to_phone: str, text: str) -> dict:
    return await _post({"messaging_product": "whatsapp", "to": to_phone, "type": "text", "text": {"body": text}})

async def send_image(to_phone: str, image_url: str, caption: str | None = None) -> dict:
    img = {"link": image_url}
    if caption:
        img["caption"] = caption
    return await _post({"messaging_product": "whatsapp", "to": to_phone, "type": "image", "image": img})

async def mark_read(message_id: str) -> None:
    try:
        await _post({"messaging_product": "whatsapp", "status": "read", "message_id": message_id})
    except Exception:
        pass
