"""Language selection: OS locale by default, manual override persisted.

Resolution order:
1. config.json "language" (explicit user choice wins)
2. environment locale (LANGUAGE / LC_ALL / LC_MESSAGES / LANG)
   - ja* -> "ja", everything else -> "en"
"""
from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QTranslator

SUPPORTED = ("ja", "en")
I18N_DIR = Path(__file__).parent / "i18n"


def system_language() -> str:
    lang = (os.environ.get("LANGUAGE") or os.environ.get("LC_ALL")
            or os.environ.get("LC_MESSAGES") or os.environ.get("LANG")
            or "")
    return "ja" if lang.lower().startswith("ja") else "en"


def resolved_language(config) -> str:
    lang = config.get("language")
    return lang if lang in SUPPORTED else system_language()


def install_translator(app, lang: str) -> QTranslator | None:
    """Load avswitch_<lang>.qm into the app. Source strings are Japanese,
    so "ja" needs no translator. Returns the translator to keep alive."""
    if lang == "ja":
        return None
    translator = QTranslator(app)
    qm = I18N_DIR / f"avswitch_{lang}.qm"
    if translator.load(str(qm)):
        app.installTranslator(translator)
        return translator
    return None
