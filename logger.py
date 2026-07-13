"""Logging configuration for the crawler system.

Provides a thread-safe singleton logger that writes to both a rotating
file and the console.
"""

import os
import logging
import threading
from logging.handlers import RotatingFileHandler
from typing import Optional


class SystemLogger:
    """Thread-safe singleton that configures root logging once.

    Sets up a rotating file handler and a console stream handler using a
    consistent format.  Subsequent calls return the already-configured
    instance.
    """

    _instance: Optional["SystemLogger"] = None
    _lock: threading.Lock = threading.Lock()

    def __new__(cls, *args, **kwargs) -> "SystemLogger":
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._setup(*args, **kwargs)
        return cls._instance

    def _setup(self, output_dir: str = "archive") -> None:
        """Create log directory and attach file + console handlers to root."""
        log_dir: str = os.path.join(output_dir, "logs")
        os.makedirs(log_dir, exist_ok=True)

        log_file: str = os.path.join(log_dir, "system.log")
        root: logging.Logger = logging.getLogger()
        root.setLevel(logging.DEBUG)

        if not root.handlers:
            formatter: logging.Formatter = logging.Formatter(
                "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
            )

            file_handler: RotatingFileHandler = RotatingFileHandler(
                log_file, maxBytes=10 * 1024 * 1024, backupCount=5, encoding="utf-8"
            )
            file_handler.setFormatter(formatter)

            console_handler: logging.StreamHandler = logging.StreamHandler()
            console_handler.setFormatter(formatter)

            root.addHandler(file_handler)
            root.addHandler(console_handler)

    def get_logger(self, name: str) -> logging.Logger:
        """Return a named child logger."""
        return logging.getLogger(name)


def setup_logging(output_dir: str = "archive") -> None:
    """Initialise system-wide logging (safe to call multiple times)."""
    SystemLogger(output_dir)


def get_logger(name: str) -> logging.Logger:
    """Convenience: return a named logger from the root hierarchy."""
    return logging.getLogger(name)
