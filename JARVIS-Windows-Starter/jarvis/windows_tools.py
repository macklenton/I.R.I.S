
import os
import subprocess
from pathlib import Path
from urllib.parse import urlsplit


def launch_chrome(url=None):
    """Launch Chrome, optionally navigating to a safe HTTP(S) URL."""

    possible_paths = [
        Path(os.environ.get("ProgramFiles", "C:/Program Files"))
        / "Google/Chrome/Application/chrome.exe",

        Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)"))
        / "Google/Chrome/Application/chrome.exe",

        Path(os.environ.get("LOCALAPPDATA", ""))
        / "Google/Chrome/Application/chrome.exe",
    ]

    chrome_path = next(
        (path for path in possible_paths if path.is_file()),
        None
    )

    if chrome_path is None:
        return False, "I couldn't find Google Chrome on this computer."

    command = [str(chrome_path)]

    if url:
        url = url.strip()
        parsed = urlsplit(url)

        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.netloc
            or parsed.username is not None
            or parsed.password is not None
        ):
            return False, (
                "Please provide a valid HTTP or HTTPS website address, "
                "for example: https://www.google.com"
            )

        command.append(url)

    try:
        subprocess.Popen(command, shell=False)
        if url:
            return True, f"Opening Chrome and navigating to {url}"
        return True, "Opening Google Chrome."

    except OSError as exc:
        return False, f"Chrome couldn't be launched: {exc}"


def launch_app(app_name):
    name = app_name.casefold().strip()

    if name in {"chrome", "google chrome"}:
        return launch_chrome()

    if name in {"vscode", "vs code", "visual studio code"}:
        try:
            subprocess.Popen(["code"], shell=False)
            return True, "Launching Visual Studio Code."
        except (FileNotFoundError, OSError):
            return False, (
                "I couldn't find the 'code' command. Open VS Code, then use "
                "Command Palette > 'Shell Command: Install code command in PATH' "
                "if available, or add VS Code to your Windows PATH."
            )

    if name in {"notepad", "calculator", "calc"}:
        command = "notepad" if name == "notepad" else "calc"
        try:
            subprocess.Popen([command], shell=False)
            return True, f"Launching {command}."
        except OSError as exc:
            return False, str(exc)

    return False, "That application isn't on my approved launch list yet."


def system_status():
    home = Path.home()
    return (
        f"Windows user folder: {home}\n"
        f"Python process: running\n"
        "Memory database: local SQLite\n"
        "Internet: not tested"
    )
