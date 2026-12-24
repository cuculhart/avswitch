"""Persistent config and profiles (JSON)."""
from __future__ import annotations

import json
import os
from pathlib import Path

CONFIG_DIR = Path(os.environ.get(
    "XDG_CONFIG_HOME", Path.home() / ".config"
)) / "avswitch"
CONFIG_FILE = CONFIG_DIR / "config.json"
PROFILES_DIR = CONFIG_DIR / "profiles"


def _load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _save_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )


class Config:
    def __init__(self) -> None:
        self.data = _load_json(CONFIG_FILE)

    def get(self, key: str, default=None):
        return self.data.get(key, default)

    def set(self, key: str, value) -> None:
        self.data[key] = value
        _save_json(CONFIG_FILE, self.data)

    # ---- profiles ----
    def list_profiles(self) -> list[str]:
        if not PROFILES_DIR.is_dir():
            return []
        return sorted(p.stem for p in PROFILES_DIR.glob("*.json"))

    def save_profile(self, name: str, payload: dict) -> None:
        _save_json(PROFILES_DIR / f"{name}.json", payload)

    def load_profile(self, name: str) -> dict | None:
        path = PROFILES_DIR / f"{name}.json"
        return _load_json(path) if path.exists() else None

    def delete_profile(self, name: str) -> None:
        try:
            (PROFILES_DIR / f"{name}.json").unlink()
        except OSError:
            pass
