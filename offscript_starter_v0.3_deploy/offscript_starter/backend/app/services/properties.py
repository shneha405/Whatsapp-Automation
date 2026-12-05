import base64
import json
import os
from pathlib import Path

_DIR = Path(__file__).resolve().parent.parent / "data"

def _load(name):
    return json.loads((_DIR / name).read_text(encoding="utf-8"))

def all_properties() -> dict:
    b64 = os.environ.get("PROPERTIES_JSON_B64")  # lets you deploy without committing the secret file
    if b64:
        return json.loads(base64.b64decode(b64).decode("utf-8"))
    return _load("properties.json")

def photos() -> dict:
    return _load("photos.json")

def find(code_or_name: str) -> dict | None:
    q = code_or_name.strip().lower()
    for p in all_properties().values():
        if q in (p["code"].lower(), p["code"].split("-")[0].lower(), p["name"].lower()):
            return p
    for p in all_properties().values():  # loose match on name
        if q in p["name"].lower():
            return p
    return None

def public_view(p: dict) -> dict:
    """Safe to show to any enquirer. Never includes private block or owner data."""
    return {k: v for k, v in p.items() if k != "private"}
