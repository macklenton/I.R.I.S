import os
import subprocess
from pathlib import Path

def launch_app(app_name):
    name = app_name.casefold().strip()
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
        f"Memory database: local SQLite\n"
        "Internet: not tested"
    )
