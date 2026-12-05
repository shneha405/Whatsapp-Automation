# OFFSCRIPT — Rental & Booking Automation

Initial development scaffold for a WhatsApp-first rental and booking platform.

## Architecture
- `backend/`: FastAPI API, Claude adapter, channel-manager adapter boundary, payment adapter boundary.
- `frontend/`: Next.js admin dashboard starter.
- `infra/`: PostgreSQL via Docker Compose.
- WhatsApp Cloud API webhook is the guest entry point.
- Channel-manager availability and booking confirmation must be authoritative.

## Important
This scaffold is not production-connected. It does not send WhatsApp messages, charge payments, or create live bookings until valid credentials, vendor API documentation, and webhook configuration are supplied and tested.

## Run locally
1. Install Docker Desktop.
2. Copy `.env.example` to `.env` and fill values when available.
3. Start database: `docker compose -f infra/docker-compose.yml up -d`
4. Backend:
   ```bash
   cd backend
   python -m venv .venv
   # Windows: .venv\\Scripts\\activate
   # macOS/Linux: source .venv/bin/activate
   pip install -r requirements.txt
   uvicorn app.main:app --reload
   ```
5. Frontend:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```

## Required vendor inputs before live integration
- Meta WhatsApp Business Account ID, Phone Number ID, permanent/system-user access token, app secret, verify token, approved message templates.
- Anthropic API key and chosen Claude model.
- Channel-manager name, API documentation, sandbox credentials, webhook/event documentation, and written API access approval.
- Payment gateway account and webhook signing secret if online payments are enabled.

Never commit `.env` or share API keys in chat.

## v0.2 additions (WhatsApp bot)
- `backend/app/data/properties.json`: property knowledge base (public fields + private block). Contains lock codes and Wi-Fi passwords, so it is git-ignored. Keep it private.
- `backend/app/data/photos.json`: map each property code to a list of public HTTPS image URLs. The bot sends them via WhatsApp when guests ask.
- `services/claude.py`: Claude tool-use loop (list/get property info, send photos, availability, gated check-in details, escalate).
- Webhook verifies the Meta signature, de-duplicates message IDs, stores history, replies in the background.
- Staff endpoints (header `X-Admin-Secret`): `POST /admin/confirmed-stays` (unlocks check-in details for a guest) and `POST /admin/conversations/{phone}/takeover`.
- `check_availability` is intentionally unconnected until you choose a channel manager or sheet. Until then the bot escalates price and availability questions.

## Deploy
- Docker image: `backend/Dockerfile`. Full VPS stack: `infra/docker-compose.prod.yml`.
- Private property data: either keep `backend/app/data/properties.json` in the image (private registry only), or set `PROPERTIES_JSON_B64` to the base64 of that file:
  `base64 -w0 backend/app/data/properties.json` (macOS: `base64 -i backend/app/data/properties.json`).
- Set `APP_ENV=production` and a real `APP_SECRET`.
