"""Laedt .env (Secrets) und config.yaml (Kriterien) zentral."""
from __future__ import annotations

from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent


def load_config(path: str | Path | None = None) -> dict:
    """Liest .env in die Umgebung und gibt config.yaml als dict zurueck."""
    load_dotenv(ROOT / ".env")
    cfg_path = Path(path) if path else ROOT / "config.yaml"
    with open(cfg_path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    # data_dir relativ zum Projekt-Root aufloesen.
    data_dir = Path(cfg["output"]["data_dir"])
    if not data_dir.is_absolute():
        cfg["output"]["data_dir"] = str(ROOT / data_dir)
    return cfg
