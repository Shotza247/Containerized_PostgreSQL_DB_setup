import psycopg2

from utils.config import DB_CONFIG
from utils.logging_config import logger


def connect():
    try:
        logger.info("Connecting to PostgreSQL (%s:%s/%s)...", DB_CONFIG["host"], DB_CONFIG["port"], DB_CONFIG["database"])
        connection = psycopg2.connect(**DB_CONFIG)
        logger.info("Database connection established successfully.")
        return connection
    except Exception:
        logger.exception("Database connection failed.")
        raise