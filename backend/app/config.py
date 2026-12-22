import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
DATA = Path(os.getenv("DATA_DIR", ROOT / "data"))
DATA.mkdir(parents=True, exist_ok=True)
DB_URL = os.getenv("DB_URL") or "sqlite:///" + str(DATA / "careerly.db")
if DB_URL.startswith(("postgres://", "postgresql://")):
    DB_URL = "postgresql+psycopg://" + DB_URL.split("://", 1)[1]
JWT_SECRET = os.getenv("JWT_SECRET")
if not JWT_SECRET:
    keyfile = DATA / ".session-key"
    if not keyfile.exists():
        try:
            with keyfile.open("x") as f:
                f.write(secrets.token_hex(48))
            keyfile.chmod(0o600)
        except FileExistsError:
            pass
    JWT_SECRET = keyfile.read_text().strip()
if len(JWT_SECRET) < 32:
    raise RuntimeError("JWT_SECRET must be at least 32 characters")
GEMINI_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
SYNC = os.getenv("JOB_SYNC", "on") == "on"
SECURE = os.getenv("HTTPS_ONLY") == "1"
ALLOW_DEMO = os.getenv("DEMO", "on") == "on"
