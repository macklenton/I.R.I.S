
import os
import re
from pathlib import Path

SKIP_DIRS = {
    "node_modules", ".git", ".venv", "venv",
    "__pycache__", "AppData", "Windows",
    "Program Files", "Program Files (x86)",
    "dist", "build", ".next"
}

SUPPORTED_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx",
    ".html", ".css", ".json", ".md", ".txt",
    ".java", ".c", ".cpp", ".h", ".cs",
    ".php", ".sql", ".xml", ".yaml", ".yml",
    ".toml", ".ini", ".ps1"
}

# Files that should never be inspected by Scout.
SENSITIVE_NAMES = {
    ".env",
    "credentials.json",
    "secrets.json",
    "service-account.json",
    "service_account.json",
    "id_rsa",
    "id_ed25519",
    "known_hosts"
}

SENSITIVE_PATTERNS = (
    "firebase-adminsdk",
    "service-account",
    "service_account",
    "credentials",
    "private-key",
    "private_key",
    "secret"
)

SENSITIVE_EXTENSIONS = {
    ".pem", ".key", ".p12", ".pfx",
    ".jks", ".keystore"
}

MAX_FILE_SIZE = 1_000_000
MAX_RESULTS = 30


def is_sensitive_file(path):
    """Identify files that may contain credentials or private keys."""
    path = Path(path)
    name = path.name.casefold()

    if name in SENSITIVE_NAMES:
        return True

    # Exclude .env and .env.* files.
    if name == ".env" or name.startswith(".env."):
        return True

    if path.suffix.casefold() in SENSITIVE_EXTENSIONS:
        return True

    if any(pattern in name for pattern in SENSITIVE_PATTERNS):
        return True

    # Detect common credential JSON files even when renamed.
    if path.suffix.casefold() == ".json":
        try:
            if path.stat().st_size > MAX_FILE_SIZE:
                return True

            with path.open(
                "r", encoding="utf-8-sig", errors="replace"
            ) as file:
                beginning = file.read(64_000).casefold()

            credential_markers = (
                '"type": "service_account"',
                '"private_key"',
                '"client_secret"',
                '"refresh_token"',
                '"private_key_id"'
            )

            if any(marker in beginning for marker in credential_markers):
                return True

        except OSError:
            # Fail closed if the file cannot be checked.
            return True

    return False


def allowed_path(path, roots):
    """Only inspect files inside configured search directories."""
    try:
        target = Path(path).resolve()

        for root_text in roots:
            root = Path(
                os.path.expandvars(root_text)
            ).expanduser().resolve()

            if target == root or root in target.parents:
                return True

    except (OSError, ValueError, RuntimeError):
        pass

    return False


def iter_files(root):
    """Walk directories while excluding sensitive files."""
    for current, dirs, files in os.walk(root, topdown=True):

        dirs[:] = [
            d for d in dirs
            if d not in SKIP_DIRS and not d.startswith(".")
        ]

        for filename in files:
            path = Path(current) / filename

            if is_sensitive_file(path):
                continue

            if path.suffix.casefold() in SUPPORTED_EXTENSIONS:
                yield path


def search_filename(query, roots, limit=MAX_RESULTS):
    """Find files by filename without exposing credentials."""
    query = query.casefold().strip()

    if not query:
        return []

    results = []

    for root_text in roots:
        root = Path(
            os.path.expandvars(root_text)
        ).expanduser()

        if not root.is_dir():
            continue

        for path in iter_files(root):
            if query in path.name.casefold():
                results.append(path)

                if len(results) >= limit:
                    return results

    return results


def search_content(query, roots, limit=MAX_RESULTS):
    """Search inside supported, non-sensitive text files."""
    query = query.casefold().strip()

    if not query:
        return []

    results = []

    for root_text in roots:
        root = Path(
            os.path.expandvars(root_text)
        ).expanduser()

        if not root.is_dir():
            continue

        for path in iter_files(root):
            try:
                if path.stat().st_size > MAX_FILE_SIZE:
                    continue

                with path.open(
                    "r", encoding="utf-8-sig", errors="replace"
                ) as file:

                    for line_number, line in enumerate(file, 1):
                        if query in line.casefold():
                            results.append(
                                (path, line_number, line.strip()[:180])
                            )
                            break

                if len(results) >= limit:
                    return results

            except (OSError, UnicodeError):
                continue

    return results


def read_text_file(path_text, roots):
    """Read supported text files without modifying them."""
    path = Path(
        os.path.expandvars(
            path_text.strip().strip('"')
        )
    ).expanduser()

    if not allowed_path(path, roots):
        return None, "Access denied: file is outside configured search folders."

    if not path.is_file():
        return None, f"File not found: {path}"

    if is_sensitive_file(path):
        return None, "Access denied: Scout cannot read credential or sensitive files."

    if path.suffix.casefold() not in SUPPORTED_EXTENSIONS:
        return None, "This file format is not supported for text inspection."

    try:
        if path.stat().st_size > MAX_FILE_SIZE:
            return None, "File is too large. Maximum supported size is 1 MB."

        content = path.read_text(
            encoding="utf-8-sig",
            errors="replace"
        )

        return content, None

    except OSError as exc:
        return None, f"Could not read file: {exc}"


def project_structure(path_text, roots, max_items=100):
    """Return a limited directory tree without sensitive filenames."""
    root = Path(
        os.path.expandvars(
            path_text.strip().strip('"')
        )
    ).expanduser()

    if not allowed_path(root, roots):
        return None, "Access denied: folder is outside configured search folders."

    if not root.is_dir():
        return None, f"Folder not found: {root}"

    output = [f"PROJECT: {root}"]
    count = 0

    for current, dirs, files in os.walk(root, topdown=True):

        dirs[:] = sorted(
            d for d in dirs
            if d not in SKIP_DIRS and not d.startswith(".")
        )

        current_path = Path(current)
        depth = len(current_path.relative_to(root).parts)
        indent = "  " * depth

        for directory in sorted(dirs):
            output.append(f"{indent}[DIR] {directory}")
            count += 1

        for filename in sorted(files):
            path = Path(current) / filename

            if is_sensitive_file(path):
                continue

            output.append(f"{indent}[FILE] {filename}")
            count += 1

        if count >= max_items:
            output.append("... Output limit reached.")
            break

    return output, None
