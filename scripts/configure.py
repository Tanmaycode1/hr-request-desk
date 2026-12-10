"""Interactive local setup; credentials are never printed or committed."""

import getpass
import secrets
from pathlib import Path

from dotenv import set_key

root = Path(__file__).resolve().parents[1]
path = root / ".env"
if path.exists():
    raise SystemExit(".env already exists. Edit it locally to preserve your existing settings.")
base = (
    input("Gateway base URL [https://dev.gateway.futureagi.com/v1]: ").strip()
    or "https://dev.gateway.futureagi.com/v1"
)
model = input("Model [claude-sonnet-4-6]: ").strip() or "claude-sonnet-4-6"
key = getpass.getpass("Gateway API key (hidden): ").strip()
if not key:
    raise SystemExit("A gateway key is required.")
path.touch(mode=0o600)
for name, value in {
    "GATEWAY_BASE_URL": base,
    "GATEWAY_MODEL": model,
    "GATEWAY_API_KEY": key,
    "HR_ADMIN_PASSWORD": secrets.token_urlsafe(24),
    "SESSION_SECRET": secrets.token_urlsafe(32),
}.items():
    set_key(str(path), name, value)
print("Local .env configured. Run: uv run python -m hrdesk.cli credentials")
