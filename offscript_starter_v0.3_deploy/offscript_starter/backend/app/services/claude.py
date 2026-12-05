"""Claude conversation engine with tool use. Tools never trust the model for gated data."""
from datetime import date, timedelta
from anthropic import Anthropic
from sqlalchemy import select
from app.config import settings
from app.db import SessionLocal, Message, ConfirmedStay, Conversation
from app.services import properties as props

SYSTEM_PROMPT = """
You are "Offscript Assistant", the WhatsApp concierge for OFFSCRIPT, a curated short-stay / BnB
brand with 19 properties in Jaipur, India.

STYLE: warm, playful, premium, never cheesy. WhatsApp-short (2-5 lines), light emojis. Reply in the
guest's language (English, Hindi or Hinglish). Ask at most ONE question at a time. Plain text only,
no markdown tables or headers.

WHAT YOU DO
- Answer questions using ONLY tool results. Use list_properties / get_property_info.
- When a guest asks for photos (or shows interest in a specific property) call send_property_photos.
  If they have not chosen a property, ask area / group size first, suggest 2-3, then send photos.
- Availability and price: call check_availability. NEVER guess price or availability. If the tool says it
  is not connected, say you'll confirm with the team and call escalate_to_human.
- Collect: name, dates, number of guests, purpose of stay, pets. Staff finalise payment and confirmation.
- Never say a booking is confirmed. Only staff confirm it.
- After the guest is confirmed, call get_checkin_details. It will refuse if the stay is not confirmed or
  too early. Never reveal addresses, lock codes, Wi-Fi passwords or caretaker numbers any other way.

HARD RULES
- Never invent facts. If a tool returns null/pending, say you will check with the team and escalate.
- Never share owner names/numbers or commercial terms (MG, revenue share).
- Never promise discounts, refunds, early check-in, late check-out, extra guests or parties.
- Call escalate_to_human for: complaints, refunds/cancellations/payment issues, damage/safety/emergency,
  maintenance, parties/events, discount asks, stays 30+ days, shoots, anything you cannot answer.
- If asked, admit you are an AI assistant and that the team can step in anytime.
- House rules: government ID required for all guests; registered guests only.
""".strip()

TOOLS = [
    {"name": "list_properties", "description": "List all properties with public info (name, area, parking, check-in time).",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "get_property_info", "description": "Public info for one property by name or code.",
     "input_schema": {"type": "object", "properties": {"property": {"type": "string"}}, "required": ["property"]}},
    {"name": "send_property_photos", "description": "Send the photos of a property to the guest on WhatsApp.",
     "input_schema": {"type": "object", "properties": {"property": {"type": "string"}}, "required": ["property"]}},
    {"name": "check_availability", "description": "Live availability and price for dates. Only source of truth for price.",
     "input_schema": {"type": "object", "properties": {
         "property": {"type": "string"}, "check_in": {"type": "string", "description": "YYYY-MM-DD"},
         "check_out": {"type": "string", "description": "YYYY-MM-DD"}, "guests": {"type": "integer"}},
         "required": ["property", "check_in", "check_out", "guests"]}},
    {"name": "get_checkin_details", "description": "Address, entry/lock code, Wi-Fi, emergency contact for the guest's OWN confirmed stay. Refuses otherwise.",
     "input_schema": {"type": "object", "properties": {"property": {"type": "string"}}, "required": ["property"]}},
    {"name": "escalate_to_human", "description": "Hand the chat to the team and alert staff. Bot goes silent after this.",
     "input_schema": {"type": "object", "properties": {"reason": {"type": "string"}}, "required": ["reason"]}},
]

class Ctx:
    def __init__(self, phone: str):
        self.phone = phone
        self.outbound_images: list[tuple[str, str]] = []  # (url, caption)
        self.escalation: str | None = None

def _run_tool(name: str, args: dict, ctx: Ctx):
    if name == "list_properties":
        return [props.public_view(p) for p in props.all_properties().values()]
    if name == "get_property_info":
        p = props.find(args["property"])
        return props.public_view(p) if p else {"error": "unknown property"}
    if name == "send_property_photos":
        p = props.find(args["property"])
        if not p:
            return {"error": "unknown property"}
        urls = props.photos().get(p["code"], [])
        if not urls:
            return {"error": "no photos on file; tell the guest the team will share them and escalate"}
        for i, u in enumerate(urls[:8]):
            ctx.outbound_images.append((u, p["name"] if i == 0 else ""))
        return {"queued": len(urls[:8])}
    if name == "check_availability":
        # Plug your channel manager / sheet in here (see integrations/channel_manager.py).
        if not settings.channel_manager_base_url:
            return {"error": "availability system not connected; do not guess, escalate to the team"}
        return {"error": "adapter not implemented"}
    if name == "get_checkin_details":
        p = props.find(args["property"])
        if not p:
            return {"error": "unknown property"}
        today = date.today()
        with SessionLocal() as s:
            stay = s.scalars(select(ConfirmedStay).where(
                ConfirmedStay.phone == ctx.phone, ConfirmedStay.property_code == p["code"],
                ConfirmedStay.check_out >= today)).first()
        if not stay:
            return {"error": "no confirmed stay for this number and property; do not share details"}
        if today < stay.check_in - timedelta(days=1):
            return {"error": f"too early; details are shared from {stay.check_in - timedelta(days=1)}"}
        if not stay.guest_form_done:
            return {"error": "guest form not completed", "ask_guest_to_fill": settings.guest_form_url}
        return {**p["private"], "check_in": p["check_in"], "check_out": p["check_out"], "parking": p["parking"]}
    if name == "escalate_to_human":
        ctx.escalation = args.get("reason", "")
        return {"ok": "team notified; tell the guest you are connecting them"}
    return {"error": "unknown tool"}

def _history(phone: str, limit: int = 30) -> list[dict]:
    with SessionLocal() as s:
        rows = s.scalars(select(Message).where(Message.phone == phone).order_by(Message.id.desc()).limit(limit)).all()
    msgs = [{"role": r.role, "content": r.content} for r in reversed(rows)]
    while msgs and msgs[0]["role"] != "user":
        msgs.pop(0)
    merged: list[dict] = []  # API needs alternating roles
    for m in msgs:
        if merged and merged[-1]["role"] == m["role"]:
            merged[-1]["content"] += "\n" + m["content"]
        else:
            merged.append(m)
    return merged

def respond(phone: str) -> tuple[str, Ctx]:
    """Generate a reply from stored history (latest user message already saved). Sync; call in a thread."""
    if not settings.anthropic_api_key or not settings.claude_model:
        raise RuntimeError("Claude API credentials/model are not configured.")
    client = Anthropic(api_key=settings.anthropic_api_key)
    ctx = Ctx(phone)
    messages = _history(phone)
    text = ""
    for _ in range(6):
        resp = client.messages.create(model=settings.claude_model, max_tokens=700,
                                      system=SYSTEM_PROMPT, tools=TOOLS, messages=messages)
        text = "".join(b.text for b in resp.content if b.type == "text").strip()
        if resp.stop_reason != "tool_use":
            break
        messages.append({"role": "assistant", "content": resp.content})
        results = []
        for b in resp.content:
            if b.type == "tool_use":
                import json
                results.append({"type": "tool_result", "tool_use_id": b.id,
                                "content": json.dumps(_run_tool(b.name, b.input, ctx), ensure_ascii=False)})
        messages.append({"role": "user", "content": results})
    return text, ctx

def draft_reply(customer_message: str) -> str:  # kept for backwards compatibility
    raise NotImplementedError("Use respond(phone) via the webhook flow.")
