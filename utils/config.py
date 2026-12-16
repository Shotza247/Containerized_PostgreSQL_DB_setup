import os
from dotenv import load_dotenv

load_dotenv()

_password = os.getenv("DB_PASSWORD")
if not _password:
    raise RuntimeError("DB_PASSWORD is not set. Copy .env.example to .env and set a strong password.")

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", "5432")),
    "database": os.getenv("DB_NAME", "futuremart_db"),
    "user": os.getenv("DB_USER", "futuremart_admin"),
    "password": _password,
}

MARQUEZ_CONFIG = {
    "url": os.getenv("MARQUEZ_URL", "http://localhost:5000"),
    "namespace": os.getenv("MARQUEZ_NAMESPACE", "futuremart_oltp"),
    "enabled": os.getenv("LINEAGE_ENABLED", "true").lower() in ("true", "1", "yes"),
    "timeout": float(os.getenv("LINEAGE_TIMEOUT", "0.5")),
}