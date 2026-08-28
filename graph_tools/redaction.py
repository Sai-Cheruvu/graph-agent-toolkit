"""Redaction applied to anything that reaches the audit log.

An audit log of mailbox activity is itself sensitive. Logging the full body of
every message an agent read turns a security control into a second copy of the
mailbox, in a place with weaker access controls than the mailbox.
"""

from __future__ import annotations

import re
from typing import Any

_EMAIL = re.compile(r"\b([\w.+-])[\w.+-]*@([\w-]+\.[\w.]+)\b")
_PHONE = re.compile(r"\+?\d[\d\s()-]{7,}\d")

_SENSITIVE_KEYS = {"body", "content", "bodyPreview", "attachments"}


def redact_text(text: str) -> str:
    text = _EMAIL.sub(lambda m: f"{m.group(1)}***@{m.group(2)}", text)
    return _PHONE.sub("[phone]", text)


def redact(value: Any, _depth: int = 0) -> Any:
    if _depth > 6:
        return "[truncated]"
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if key in _SENSITIVE_KEYS:
                out[key] = f"[redacted {len(str(item))} chars]"
            else:
                out[key] = redact(item, _depth + 1)
        return out
    if isinstance(value, list):
        return [redact(v, _depth + 1) for v in value[:10]]
    return value
