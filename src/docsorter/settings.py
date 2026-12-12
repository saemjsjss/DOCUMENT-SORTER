"""Per-PC settings (just the save folder for now), kept as JSON in %APPDATA%\\DocumentSorter."""

from __future__ import annotations

import json
import os
from pathlib import Path


def settings_path() -> Path:
    base = os.environ.get("APPDATA")
    root = Path(base) if base else Path.home() / "AppData" / "Roaming"
    return root / "DocumentSorter" / "settings.json"


def load_settings(path: Path) -> dict:
    """Missing, unreadable or not-a-dict files give {} so the app always starts with defaults."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_settings(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
