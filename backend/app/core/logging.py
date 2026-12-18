"""Structured logging configuration for the BlindGuard backend."""

from __future__ import annotations

import logging


def configure_logging(level: str = "INFO") -> None:
    """Configure readable timestamped application logging once."""
    root = logging.getLogger()
    if root.handlers:
        return
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
