
import os
import stat
from pathlib import Path


SKIP_DIRS = {
    "node_modules",
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "appdata",
    "windows",
    "program files",
    "program files (x86)",
    "$recycle.bin",
    "system volume information",
    "dist",
    "build",
    ".next",
    ".cache",
}

SENSITIVE_NAMES = {
    ".env",
    ".env.local",
    ".env.production",
    "credentials.json",
    "secrets.json",
    "service-account.json",
    "id_rsa",
    "id_ed25519",
    "known_hosts",
}

SENSITIVE_HINTS = (
    "firebase-adminsdk",
    "service-account",
    "private-key",
    "credentials",
    "secret",
)

IGNORED_FILES = {
    "desktop.ini",
    "thumbs.db",
}

DEFAULT_LIMIT = 50
MAX_DEPTH = 15


def _normalise(value):
    return str(value).casefold().strip()


def _is_sensitive(path):
    """Prevent sensitive filenames from appearing in search results."""

    name = path.name.casefold()

    if name in SENSITIVE_NAMES:
        return True

    if name in IGNORED_FILES:
        return True

    if any(hint in name for hint in SENSITIVE_HINTS):
        return True

    if path.suffix.casefold() in {
        ".pem",
        ".key",
        ".p12",
        ".pfx",
        ".jks",
        ".keystore",
    }:
        return True

    return False


def _is_reparse_point(path):
    """Detect Windows junctions and other reparse points."""

    try:
        attributes = path.stat(
            follow_symlinks=False
        ).st_file_attributes

        return bool(
            attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
        )

    except (OSError, AttributeError):
        return False


def _prepare_roots(roots):
    """Return existing, unique search roots."""

    prepared = []
    seen = set()

    for root_text in roots:
        try:
            root = Path(
                os.path.expandvars(str(root_text))
            ).expanduser()

            if not root.exists() or not root.is_dir():
                continue

            key = str(root.resolve()).casefold()

            if key not in seen:
                prepared.append(root)
                seen.add(key)

        except (OSError, RuntimeError):
            continue

    return prepared


def _walk_directories(roots, max_depth=MAX_DEPTH):
    """Walk configured folders without entering system/cache directories."""

    for root in _prepare_roots(roots):

        def on_error(_error):
            # Ignore inaccessible folders and continue.
            return

        try:
            for current, dirs, files in os.walk(
                root,
                topdown=True,
                followlinks=False,
                onerror=on_error,
            ):
                current_path = Path(current)

                try:
                    depth = len(
                        current_path.relative_to(root).parts
                    )
                except ValueError:
                    dirs[:] = []
                    continue

                if depth >= max_depth:
                    dirs[:] = []
                else:
                    safe_dirs = []

                    for directory in dirs:
                        if directory.casefold() in SKIP_DIRS:
                            continue

                        if directory.startswith("."):
                            continue

                        child = current_path / directory

                        if _is_reparse_point(child):
                            continue

                        safe_dirs.append(directory)

                    dirs[:] = safe_dirs

                yield current_path, files

        except (OSError, PermissionError):
            continue


def search_files(filename, roots, limit=DEFAULT_LIMIT):
    """
    Search file names across all configured locations.

    Supports all file extensions, including PDF, DOCX, XLSX,
    PPTX, images, ZIP and source code.

    Returns a list of Path objects for compatibility
    with the existing CommandRouter.
    """

    needle = _normalise(filename)

    if not needle:
        return []

    matches = []
    seen = set()

    for current, files in _walk_directories(roots):

        for name in files:
            path = current / name

            if _is_sensitive(path):
                continue

            if needle not in _normalise(name):
                continue

            try:
                if not path.is_file() or _is_reparse_point(path):
                    continue

                key = str(path.resolve()).casefold()

                if key in seen:
                    continue

                matches.append(path)
                seen.add(key)

                if len(matches) >= limit:
                    return matches

            except (OSError, RuntimeError):
                continue

    return matches


def search_folders(folder_name, roots, limit=DEFAULT_LIMIT):
    """Search for folder names across configured locations."""

    needle = _normalise(folder_name)

    if not needle:
        return []

    matches = []
    seen = set()

    for current, _files in _walk_directories(roots):

        try:
            with os.scandir(current) as entries:
                for entry in entries:

                    if not entry.is_dir(follow_symlinks=False):
                        continue

                    if entry.name.casefold() in SKIP_DIRS:
                        continue

                    if entry.name.startswith("."):
                        continue

                    path = Path(entry.path)

                    if _is_reparse_point(path):
                        continue

                    if needle not in _normalise(entry.name):
                        continue

                    key = str(path.resolve()).casefold()

                    if key in seen:
                        continue

                    matches.append(path)
                    seen.add(key)

                    if len(matches) >= limit:
                        return matches

        except (OSError, PermissionError):
            continue

    return matches


def search_everything(query, roots, limit=DEFAULT_LIMIT):
    """Find matching files and folders together."""

    return {
        "files": search_files(query, roots, limit),
        "folders": search_folders(query, roots, limit),
    }


def open_path(path_text):
    """Open a file or folder using the Windows default application."""

    try:
        path = Path(
            os.path.expandvars(
                path_text.strip().strip('"')
            )
        ).expanduser()

        if not path.exists():
            return False, f"Path not found: {path}"

        if _is_sensitive(path):
            return False, "Opening this sensitive file is blocked."

        os.startfile(str(path))

        return True, f"Opened: {path}"

    except (OSError, ValueError) as error:
        return False, f"Could not open path: {error}"


def open_known_folder(folder_name):
    """Open common Windows user folders, including redirected OneDrive folders."""

    home = Path.home()
    onedrive = home / "OneDrive"

    folders = {
        "desktop": [
            onedrive / "Desktop",
            home / "Desktop",
        ],
        "documents": [
            onedrive / "Documents",
            home / "Documents",
        ],
        "downloads": [
            onedrive / "Downloads",
            home / "Downloads",
        ],
        "pictures": [
            onedrive / "Pictures",
            home / "Pictures",
        ],
        "music": [
            home / "Music",
        ],
        "videos": [
            home / "Videos",
        ],
    }

    candidates = folders.get(folder_name.casefold().strip())

    if not candidates:
        return False, f"Unknown folder: {folder_name}"

    for folder in candidates:
        if folder.exists() and folder.is_dir():
            return open_path(str(folder))

    return False, f"Could not locate the {folder_name} folder."
