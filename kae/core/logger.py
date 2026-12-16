"""Configure console and file logging for one engine instance."""

import logging
from itertools import count
from pathlib import Path

from .config import LogLevel

_logger_ids = count()


def configure_logging(root: Path, level: LogLevel) -> logging.Logger:
    """Create an isolated logger with stderr and UTF-8 file handlers."""
    logger = logging.getLogger(f"kae.engine.{next(_logger_ids)}")
    logger.setLevel(level)
    logger.propagate = False

    log_dir = root / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
    console = logging.StreamHandler()
    file = logging.FileHandler(log_dir / "kae.log", encoding="utf-8")
    for handler in (console, file):
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    return logger


def close_logging(logger: logging.Logger) -> None:
    """Remove and close the handlers attached by configure_logging."""
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()
