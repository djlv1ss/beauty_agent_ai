from __future__ import annotations

import logging
import re

_PHONE_RE = re.compile(r"\+?\d[\d\s\-().]{7,17}\d")


class PiiMaskFilter(logging.Filter):
    """Log yozuvlaridagi telefon raqamlarini yashiradi (zaxira himoya)."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:  # noqa: BLE001
            return True
        record.msg = _PHONE_RE.sub("[phone]", message)
        record.args = ()
        return True


def configure_logging(level: str = "INFO") -> None:
    logging.basicConfig(level=level.upper(), format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    for handler in logging.getLogger().handlers:
        handler.addFilter(PiiMaskFilter())
    # httpx URL'ni (ichida bot token bor) logga yozmasligi uchun
    for noisy in ("httpx", "httpcore", "anthropic", "sqlalchemy.engine"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
