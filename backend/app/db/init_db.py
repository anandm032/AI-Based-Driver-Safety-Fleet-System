"""Schema initialisation.

call_init_db() creates all tables from the models. There is deliberately no
migration framework yet; once the schema stabilises, switch to Alembic so
changes are versioned instead of create_all.
"""

import logging

from sqlalchemy import text

from app.db.base import Base
from app.db.session import get_engine

logger = logging.getLogger(__name__)


def init_db() -> None:
    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    logger.info("Database schema ensured (create_all)")


def check_connection() -> bool:
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:  # pragma: no cover - logged, never crashes health check
        logger.exception("Database connection check failed")
        return False
