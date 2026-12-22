"""Shared paths and environment configuration for GenoScript-PGx."""
from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
try:
    from dotenv import load_dotenv
    load_dotenv(PROJECT_ROOT / ".env", override=False)
except ImportError:  # Environment variables still work without the optional loader.
    pass
DATA_ROOT = PROJECT_ROOT / "data"
RAW_DATA_ROOT = DATA_ROOT / "raw" / "clinpgx"
PROCESSED_DATA_ROOT = DATA_ROOT / "processed"
MANIFEST_PATH = DATA_ROOT / "manifests" / "dataset_manifest.json"
CLINPGX_BASE_URL = os.getenv("CLINPGX_BASE_URL", "https://api.clinpgx.org")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
DRUGBANK_API_KEY = os.getenv("DRUGBANK_API_KEY")
API_HOST = os.getenv("GENOSCRIPT_API_HOST", "127.0.0.1")
API_PORT = int(os.getenv("GENOSCRIPT_API_PORT", "8000"))
APP_NAME = "GenoScript-PGx"
APP_VERSION = "0.2.0"


def get_api_key(name: str) -> str | None:
    """Return a non-empty API key from the process environment."""
    value = os.getenv(name, "").strip()
    return value or None
