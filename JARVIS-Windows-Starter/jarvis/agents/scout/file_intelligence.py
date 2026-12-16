
import os
import re
import stat
from pathlib import Path


# ============================================================
# CONFIGURATION
# ============================================================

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

# Scout can inspect the contents of these formats.
SUPPORTED_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx",
    ".html", ".css", ".json", ".md", ".txt",
    ".java", ".c", ".cpp", ".h", ".cs",
    ".php", ".sql", ".xml", ".yaml", ".yml",
    ".toml", ".ini", ".ps1",
}

# Temporary and incomplete files should not appear in normal searches.
TEMPORARY_EXTENSIONS = {
    ".tmp",
    ".temp",
    ".part",
    ".download",
    ".crdownload",
    ".partial",
    ".bak",
    ".swp",
}

SENSITIVE_NAMES = {
    ".env",
    ".env.local",
    ".env.production",
    "credentials.json",
    "secrets.json",
    "service-account.json",
    "service_account.json",
    "id_rsa",
    "id_ed25519",
    "known_hosts",
}

SENSITIVE_PATTERNS = (
    "firebase-adminsdk",
    "service-account",
    "service_account",
    "credentials",
    "private-key",
    "private_key",
    "secret",
)

SENSITIVE_EXTENSIONS = {
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".jks",
    ".keystore",
}

IGNORED_FILES = {
    "desktop.ini",
    "thumbs.db",
}

CREDENTIAL_MARKERS = {
    '"type":"service_account"',
    '"private_key"',
    '"client_secret"',
    '"refresh_token"',
    '"private_key_id"',
    '"client_id"',
}

MAX_FILE_SIZE = 1_000_000
MAX_RESULTS = 30
MAX_DEPTH = 15
MAX_PROJECT_ITEMS = 100


# ============================================================
# PATH AND SECURITY HELPERS
# ============================================================

def _normalise(value):
    """Normalise text for case-insensitive comparisons."""
    return str(value).casefold().strip()


def _normalise_path(path):
    """Expand environment variables and user-directory shortcuts."""

    return Path(
        os.path.expandvars(str(path))
    ).expanduser()


def _is_reparse_point(path):
    """
    Detect Windows junctions, symbolic links and other
    reparse points without following them.
    """

    try:
        attributes = path.stat(
            follow_symlinks=False
        ).st_file_attributes

        reparse_flag = getattr(
            stat,
            "FILE_ATTRIBUTE_REPARSE_POINT",
            0x400,
        )

        return bool(attributes & reparse_flag)

    except (OSError, AttributeError):
        return False


def _is_temporary_file(path):
    """Identify incomplete downloads and temporary files."""

    name = path.name.casefold()

    if path.suffix.casefold() in TEMPORARY_EXTENSIONS:
        return True

    if name.startswith("~$"):
        return True

    if name.endswith((".tmp", ".temp", ".download")):
        return True

    return False


def is_sensitive_file(path):
    """
    Identify files that may contain credentials,
    authentication tokens or private keys.

    Fails closed if a JSON file cannot be checked.
    """

    path = Path(path)
    name = path.name.casefold()

    if name in SENSITIVE_NAMES:
        return True

    if name.startswith(".env."):
        return True

    if name in IGNORED_FILES:
        return True

    if path.suffix.casefold() in SENSITIVE_EXTENSIONS:
        return True

    if any(pattern in name for pattern in SENSITIVE_PATTERNS):
        return True

    # Inspect small JSON files for common credential markers.
    if path.suffix.casefold() == ".json":

        try:
            size = path.stat().st_size

            if size > MAX_FILE_SIZE:
                return True

            with path.open(
                "r",
                encoding="utf-8-sig",
                errors="replace",
            ) as file:
                beginning = file.read(64_000)

            compact_content = re.sub(
                r"\s+",
                "",
                beginning.casefold(),
            )

            if any(
                marker in compact_content
                for marker in CREDENTIAL_MARKERS
            ):
                return True

        except (OSError, PermissionError):
            return True

    return False


def _prepare_roots(roots):
    """Return existing, unique directory roots."""

    prepared = []
    seen = set()

    for root_text in roots:

        try:
            root = _normalise_path(root_text)

            if not root.exists() or not root.is_dir():
                continue

            resolved = root.resolve()
            key = str(resolved).casefold()

            if key not in seen:
                prepared.append(root)
                seen.add(key)

        except (OSError, RuntimeError, ValueError):
            continue

    return prepared


def allowed_path(path, roots):
    """
    Only permit Scout to inspect paths inside configured roots.

    Resolve paths before checking to prevent traversal through
    symbolic links to locations outside the configured roots.
    """

    try:
        target = _normalise_path(path).resolve()

        for root in _prepare_roots(roots):

            resolved_root = root.resolve()

            if (
                target == resolved_root
                or resolved_root in target.parents
            ):
                return True

    except (OSError, RuntimeError, ValueError):
        return False

    return False


# ============================================================
# DIRECTORY TRAVERSAL
# ============================================================

def _walk_directories(root, max_depth=MAX_DEPTH):
    """
    Safely traverse a directory.

    Does not follow nested symbolic links or Windows reparse
    points. The explicitly configured root itself is allowed,
    including a redirected OneDrive folder.
    """

    root = _normalise_path(root)

    if not root.is_dir():
        return

    def on_error(_error):
        # Continue when a directory cannot be accessed.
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
        return


def iter_files(root):
    """
    Yield safe, supported text files.

    This function is intended for content search and reading.
    Filename discovery uses a broader set of extensions.
    """

    for current, files in _walk_directories(root):

        for filename in files:

            path = current / filename

            if _is_temporary_file(path):
                continue

            if is_sensitive_file(path):
                continue

            if path.suffix.casefold() not in SUPPORTED_EXTENSIONS:
                continue

            try:
                if not path.is_file():
                    continue

                if _is_reparse_point(path):
                    continue

                yield path

            except OSError:
                continue


def _iter_all_files(roots):
    """
    Yield safe files of any extension.

    Used for filename discovery, not content inspection.
    """

    seen = set()

    for root in _prepare_roots(roots):

        for current, files in _walk_directories(root):

            for filename in files:

                path = current / filename

                if _is_temporary_file(path):
                    continue

                if is_sensitive_file(path):
                    continue

                try:
                    if not path.is_file():
                        continue

                    if _is_reparse_point(path):
                        continue

                    key = str(path.resolve()).casefold()

                    if key in seen:
                        continue

                    seen.add(key)

                    yield path

                except (OSError, RuntimeError):
                    continue


# ============================================================
# FILE AND FOLDER DISCOVERY
# ============================================================

def search_filename(query, roots, limit=MAX_RESULTS):
    """
    Find files by filename.

    Supports PDF, DOCX, XLSX, PPTX, images, ZIP,
    source code and other file formats.

    Does not read file contents.
    """

    query = _normalise(query)

    if not query:
        return []

    results = []

    for path in _iter_all_files(roots):

        if query in path.name.casefold():

            results.append(path)

            if len(results) >= limit:
                break

    return results


def search_folders(query, roots, limit=MAX_RESULTS):
    """Find folder names inside configured search roots."""

    query = _normalise(query)

    if not query:
        return []

    results = []
    seen = set()

    for root in _prepare_roots(roots):

        for current, _files in _walk_directories(root):

            try:
                with os.scandir(current) as entries:

                    for entry in entries:

                        if not entry.is_dir(
                            follow_symlinks=False
                        ):
                            continue

                        name = entry.name

                        if name.casefold() in SKIP_DIRS:
                            continue

                        if name.startswith("."):
                            continue

                        path = Path(entry.path)

                        if _is_reparse_point(path):
                            continue

                        if query not in name.casefold():
                            continue

                        key = str(path.resolve()).casefold()

                        if key in seen:
                            continue

                        seen.add(key)
                        results.append(path)

                        if len(results) >= limit:
                            return results

            except (OSError, PermissionError, RuntimeError):
                continue

    return results


# ============================================================
# CONTENT SEARCH
# ============================================================

def search_content(query, roots, limit=MAX_RESULTS):
    """
    Search inside supported, non-sensitive text files.

    Returns:
        [(path, line_number, snippet), ...]
    """

    query = _normalise(query)

    if not query:
        return []

    results = []
    seen = set()

    for root in _prepare_roots(roots):

        for path in iter_files(root):

            try:
                if path.stat().st_size > MAX_FILE_SIZE:
                    continue

                with path.open(
                    "r",
                    encoding="utf-8-sig",
                    errors="replace",
                ) as file:

                    for line_number, line in enumerate(file, 1):

                        if query in line.casefold():

                            key = str(path.resolve()).casefold()

                            if key not in seen:
                                results.append(
                                    (
                                        path,
                                        line_number,
                                        line.strip()[:180],
                                    )
                                )

                                seen.add(key)

                            break

                if len(results) >= limit:
                    return results

            except (OSError, PermissionError, UnicodeError):
                continue

    return results


# ============================================================
# SAFE FILE READING
# ============================================================

def read_text_file(path_text, roots):
    """
    Read supported text files without modifying them.

    Scout cannot read:
    - Files outside configured roots
    - Credential and sensitive files
    - Unsupported formats
    - Files larger than the configured size limit
    """

    try:
        path = _normalise_path(
            str(path_text).strip().strip('"')
        )

    except (ValueError, OSError):
        return None, "Invalid file path."

    if not allowed_path(path, roots):
        return (
            None,
            "Access denied: file is outside configured search folders.",
        )

    try:
        if not path.exists() or not path.is_file():
            return None, f"File not found: {path}"

    except OSError:
        return None, "Could not access the requested file."

    if is_sensitive_file(path):
        return (
            None,
            "Access denied: Scout cannot read credential or sensitive files.",
        )

    if _is_temporary_file(path):
        return None, "Access denied: this appears to be an incomplete or temporary file."

    if path.suffix.casefold() not in SUPPORTED_EXTENSIONS:
        return (
            None,
            "This file format is not supported for text inspection.",
        )

    try:
        if path.stat().st_size > MAX_FILE_SIZE:
            return (
                None,
                "File is too large. Maximum supported size is 1 MB.",
            )

        content = path.read_text(
            encoding="utf-8-sig",
            errors="replace",
        )

        return content, None

    except (OSError, PermissionError, UnicodeError) as exc:
        return None, f"Could not read file: {exc}"


# ============================================================
# PROJECT STRUCTURE
# ============================================================

def project_structure(
    path_text,
    roots,
    max_items=MAX_PROJECT_ITEMS,
):
    """
    Return a limited project directory tree.

    Sensitive files, hidden directories, temporary files,
    and system/cache directories are excluded.
    """

    try:
        root = _normalise_path(
            str(path_text).strip().strip('"')
        )

    except (ValueError, OSError):
        return None, "Invalid folder path."

    if not allowed_path(root, roots):
        return (
            None,
            "Access denied: folder is outside configured search folders.",
        )

    if not root.is_dir():
        return None, f"Folder not found: {root}"

    output = [f"PROJECT: {root}"]
    count = 0

    def add_item(value):
        nonlocal count

        if count >= max_items:
            return False

        output.append(value)
        count += 1

        return True

    for current, files in _walk_directories(root):

        current_path = Path(current)

        try:
            depth = len(
                current_path.relative_to(root).parts
            )

        except ValueError:
            continue

        indent = "  " * depth

        try:
            directories = sorted(
                name
                for name in os.listdir(current_path)
                if (
                    (current_path / name).is_dir()
                    and name.casefold() not in SKIP_DIRS
                    and not name.startswith(".")
                    and not _is_reparse_point(current_path / name)
                )
            )

        except OSError:
            directories = []

        for directory in directories:

            if not add_item(
                f"{indent}[DIR] {directory}"
            ):
                output.append("... Output limit reached.")
                return output, None

        for filename in sorted(files):

            path = current_path / filename

            if is_sensitive_file(path):
                continue

            if _is_temporary_file(path):
                continue

            if not add_item(
                f"{indent}[FILE] {filename}"
            ):
                output.append("... Output limit reached.")
                return output, None

    return output, None

def list_folders(roots, limit=200):
    """
    List folders across configured search roots.

    Returns:
        (folders, truncated)

    Folders are returned as Path objects. The configured roots
    themselves are included. Hidden, skipped and reparse-point
    directories are excluded.
    """

    try:
        limit = max(1, min(int(limit), 500))
    except (TypeError, ValueError):
        limit = 200

    folders = []
    seen = set()

    def add_folder(path):
        try:
            resolved = path.resolve()
            key = str(resolved).casefold()

            if key in seen:
                return False

            seen.add(key)
            folders.append(path)
            return True

        except (OSError, RuntimeError):
            return False

    for root in _prepare_roots(roots):

        add_folder(root)

        if len(folders) > limit:
            return folders[:limit], True

        for current, _files in _walk_directories(root):

            try:
                with os.scandir(current) as entries:
                    for entry in entries:

                        if not entry.is_dir(follow_symlinks=False):
                            continue

                        name = entry.name

                        if name.startswith("."):
                            continue

                        if name.casefold() in SKIP_DIRS:
                            continue

                        path = Path(entry.path)

                        if _is_reparse_point(path):
                            continue

                        add_folder(path)

                        if len(folders) > limit:
                            return folders[:limit], True

            except (OSError, PermissionError):
                continue

    return folders, False
