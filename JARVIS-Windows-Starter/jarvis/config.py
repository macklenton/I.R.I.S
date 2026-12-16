
import json
import os
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=PROJECT_ROOT / ".env")

APP_DIR = Path.home() / ".jarvis"
APP_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = APP_DIR / "jarvis_memory.db"
CONFIG_PATH = APP_DIR / "config.json"


def get_default_search_roots():
    """
    Return existing user folders that IRIS should search.

    OneDrive's redirected Desktop and Documents are included
    explicitly because Windows reports them as reparse points.
    """

    home = Path.home()

    candidates = [
        home / "OneDrive",
        home / "OneDrive" / "Desktop",
        home / "OneDrive" / "Documents",
        home / "OneDrive" / "Pictures",
        home / "OneDrive" / "Attachments",
        home / "Documents",
        home / "Downloads",
        home / "AndroidStudioProjects",
        home / "PyCharmMiscProject",
        home / "Music",
        home / "Videos",
    ]

    roots = []
    seen = set()

    for folder in candidates:
        try:
            if not folder.exists() or not folder.is_dir():
                continue

            resolved = str(folder.resolve()).casefold()

            if resolved not in seen:
                roots.append(str(folder))
                seen.add(resolved)

        except (OSError, RuntimeError):
            continue

    return roots


DEFAULT_CONFIG = {
    "ollama_enabled": False,
    "ollama_model": "qwen2.5:1.5b",
    "search_roots": get_default_search_roots(),
}


def save_config(config):
    """Save configuration without touching the memory database."""

    APP_DIR.mkdir(parents=True, exist_ok=True)

    CONFIG_PATH.write_text(
        json.dumps(config, indent=2),
        encoding="utf-8"
    )


def load_config():
    """
    Load saved configuration and merge newly discovered search roots.

    Existing settings are preserved.
    """

    if not CONFIG_PATH.exists():
        config = DEFAULT_CONFIG.copy()
        save_config(config)
        return config

    try:
        data = json.loads(
            CONFIG_PATH.read_text(encoding="utf-8")
        )

        if not isinstance(data, dict):
            data = {}

    except (json.JSONDecodeError, OSError):
        data = {}

    config = DEFAULT_CONFIG.copy()
    config.update(data)

    existing_roots = config.get("search_roots", [])

    if not isinstance(existing_roots, list):
        existing_roots = []

    # Keep existing configured folders and add newly discovered ones.
    combined_roots = existing_roots + get_default_search_roots()

    unique_roots = []
    seen = set()

    for root in combined_roots:
        if not isinstance(root, str) or not root.strip():
            continue

        try:
            path = Path(os.path.expandvars(root)).expanduser()

            if not path.exists() or not path.is_dir():
                continue

            resolved = str(path.resolve()).casefold()

            if resolved not in seen:
                unique_roots.append(str(path))
                seen.add(resolved)

        except (OSError, RuntimeError):
            continue

    config["search_roots"] = unique_roots

    # Persist the merged roots while preserving other saved settings.
    save_config(config)

    return config
