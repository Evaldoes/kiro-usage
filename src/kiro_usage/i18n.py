"""Inglês por padrão; português quando o locale for pt (ou KIRO_USAGE_LANG=pt)."""
from __future__ import annotations

import os


def lang() -> str:
    for var in ("KIRO_USAGE_LANG", "LC_ALL", "LC_MESSAGES", "LANG"):
        v = os.environ.get(var)
        if v:
            return "pt" if v.lower().startswith("pt") else "en"
    return "en"


def L(en: str, pt: str) -> str:
    return pt if lang() == "pt" else en
