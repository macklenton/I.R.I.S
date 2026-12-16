
import json
from pathlib import Path

from dotenv import load_dotenv

# Locate the project root and load its .env file.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=PROJECT_ROOT / ".env")

# Preserve existing IRIS data and configuration.
APP_DIR = Path.home() / ".jarvis"
APP_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = APP_DIR / "jarvis_memory.db"
CONFIG_PATH = APP_DIR / "config.json"

DEFAULT_CONFIG = {
    "ollama_enabled": False,
    "ollama_model": "qwen2.5:1.5b",
    "search_roots": [
        str(Path.home() / "Desktop"),
        str(Path.home() / "Documents"),
        str(Path.home() / "Downloads"),
    ],
}


def load_config():
    if not CONFIG_PATH.exists():
        save_config(DEFAULT_CONFIG)

    try:
        data = json.loads(
            CONFIG_PATH.read_text(encoding="utf-8")
        )
    except (OSError, json.JSONDecodeError):
        data = {}

    merged = DEFAULT_CONFIG.copy()
    merged.update(data)

    return merged


def save_config(data):
    CONFIG_PATH.write_text(
        json.dumps(data, indent=2),
        encoding="utf-8"
    )
