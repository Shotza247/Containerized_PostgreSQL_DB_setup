import os
from dotenv import load_dotenv

load_dotenv()

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", "5432")),
    "database": os.getenv("DB_NAME", "futuremart_db"),
    "user": os.getenv("DB_USER", "futuremart_admin"),
    "password": os.getenv("DB_PASSWORD", "futuremart_secret_pwd"),
}