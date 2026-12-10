import logging

from .config import load_settings
from .db import migrate
from .logs import setup_logging

if __name__ == "__main__":
    setup_logging()
    names = migrate(load_settings().database_url)
    logging.getLogger("migrate").info("migrations applied", extra={"fields": {"applied": names}})
