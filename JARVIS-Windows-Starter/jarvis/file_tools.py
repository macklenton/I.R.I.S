import os
from pathlib import Path

SKIP_DIRS = {
    "node_modules", ".git", ".venv", "venv", "__pycache__",
    "AppData", "Windows", "Program Files", "Program Files (x86)"
}

def search_files(filename, roots, limit=30):
    """Search filenames only; does not read file contents."""
    needle = filename.casefold().strip()
    if not needle:
        return []

    matches = []
    for root_text in roots:
        root = Path(os.path.expandvars(root_text)).expanduser()
        if not root.exists() or not root.is_dir():
            continue
        for current, dirs, files in os.walk(root, topdown=True):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
            for name in files:
                if needle in name.casefold():
                    matches.append(Path(current) / name)
                    if len(matches) >= limit:
                        return matches
    return matches

def open_path(path_text):
    path = Path(os.path.expandvars(path_text.strip().strip('"'))).expanduser()
    if not path.exists():
        return False, f"I couldn't find this path: {path}"
    try:
        os.startfile(str(path))
        return True, f"Opening: {path}"
    except OSError as exc:
        return False, f"Windows could not open that item: {exc}"

def open_known_folder(folder_name):
    home = Path.home()
    folders = {
        "desktop": home / "Desktop",
        "documents": home / "Documents",
        "downloads": home / "Downloads",
    }
    path = folders.get(folder_name.casefold())
    if not path or not path.exists():
        return False, f"I couldn't find your {folder_name} folder."
    return open_path(str(path))
