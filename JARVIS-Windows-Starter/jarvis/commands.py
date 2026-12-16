from urllib.parse import urlencode
import re

from .file_tools import (
    search_files,
    search_folders,
    search_everything,
    open_path,
    open_known_folder,
)
from .windows_tools import (
    launch_app,
    launch_chrome,
    system_status,
)
from .ai import ask_ollama
from .agents.scout.scout import Scout
from pathlib import Path

HELP = """IRIS COMMAND GUIDE

General:
  help                         Show this help
  remember <something>         Save a note in IRIS memory
  recall [keyword]             Recall saved notes
  status                       Show basic IRIS status

File and folder commands:
  find <name>                  Search filenames
  find folder <name>           Search folder names
  find all <name>               Search files and folders together
  open <full path>             Open a file or folder
  open downloads               Open your Downloads folder
  open documents               Open your Documents folder
  open desktop                 Open your actual Desktop
  open pictures                Open your Pictures folder
  open music                   Open your Music folder
  open videos                  Open your Videos folder

Chrome:
  open chrome                  Open Google Chrome
  open chrome <URL>            Open Chrome at a website
  open chrome search <query>   Search Google using Chrome

Scout intelligence (read-only):
  scout find <filename>        Find project files
  scout search <keyword>       Search inside project files
  scout read "<full path>"     Read a permitted text file
  scout inspect "<folder>"     Inspect a project structure
  scout web <question>         Search the internet
  scout research <topic>       Investigate a topic and extract sources
  scout extract <URL>          Read a webpage
  scout code <question>        Research programming and technical topics

Windows:
  launch vscode                Open Visual Studio Code
  launch notepad               Open Notepad
  launch calculator            Open Calculator

AI:
  ask <question>               Ask the optional local Ollama model

Examples:
  remember My MATCHDAY backend uses Express and Firebase.
  recall MATCHDAY
  find Abu cv
  find folder Zindua
  find all MATCHDAY
  scout find main.py
  scout search firebase
  scout inspect "C:\\Users\\HP\\Downloads\\FEDIBO-Project"
  open downloads
  open chrome
  open chrome google.com
  open chrome search Python tutorials
  ask Explain what an API is in simple terms
"""


class CommandRouter:

    def __init__(self, memory, config):
        self.memory = memory
        self.config = config
        self.scout = Scout(config)

    @staticmethod
    def is_background_command(raw):
        """
        Identify commands that may take longer to execute.

        File discovery and Scout operations can involve directory
        traversal or internet requests, so they should not block
        the UI thread.
        """

        lower = raw.strip().casefold()

        return (
            lower.startswith("scout ")
            or lower.startswith("ask ")
            or lower.startswith("find ")
        )

    def handle(self, raw):
        text = raw.strip()

        if not text:
            return "Please type a command."

        lower = text.casefold()

        try:

            # --------------------------------------------------
            # GENERAL COMMANDS
            # --------------------------------------------------

            if lower in {"help", "commands"}:

                return HELP

            # Natural language: find Wildquest folder
            if lower.startswith("find ") and lower.endswith(
                (" folder", " folders")
            ):
                query = text[5:].strip()

                query = re.sub(
                    r"\s+folders?$",
                    "",
                    query,
                    flags=re.IGNORECASE,
                ).strip()

                if not query:
                    return "Please specify the folder name."

                results = search_folders(
                    query,
                    self.config.get("search_roots", []),
                )

                if not results:
                    return f"I couldn't find any folders matching '{query}'."

                return (
                    f"I found {len(results)} matching folders:\n\n"
                    + "\n".join(
                        f"{i}. {path}"
                        for i, path in enumerate(results, 1)
                    )
                )

            if lower.startswith("remember "):
                note = text[len("remember "):].strip()

                if not note:
                    return "Tell me what you want IRIS to remember."

                stamp = self.memory.remember(note)

                return (
                    f"I saved that in local IRIS memory at {stamp}."
                )

            if lower == "recall" or lower.startswith("recall "):
                keyword = text[len("recall"):].strip() or None
                notes = self.memory.recall(keyword)

                if not notes:
                    return (
                        "I couldn't find any saved notes matching that."
                    )

                return "\n".join(
                    f"{i}. {note}\n   Saved: {created}"
                    for i, (note_id, note, created)
                    in enumerate(notes, 1)
                )

            # --------------------------------------------------
            # FILE AND FOLDER DISCOVERY
            # --------------------------------------------------

            if lower.startswith("find folder "):
                query = text[len("find folder "):].strip()

                if not query:
                    return "Please specify the folder name to find."

                roots = self.config.get("search_roots", [])

                results = search_folders(query, roots)

                if not results:
                    return (
                        f"I couldn't find any folders matching '{query}'."
                    )

                return (
                    f"I found {len(results)} matching folders:\n\n"
                    + "\n".join(
                        f"{i}. {path}"
                        for i, path in enumerate(results, 1)
                    )
                )

            if lower.startswith("find all "):
                query = text[len("find all "):].strip()

                if not query:
                    return "Please specify a name to search for."

                roots = self.config.get("search_roots", [])

                results = search_everything(query, roots)

                files = results.get("files", [])
                folders = results.get("folders", [])

                if not files and not folders:
                    return (
                        f"I couldn't find files or folders matching '{query}'."
                    )

                output = [
                    f"IRIS SEARCH RESULTS FOR: {query}",
                    "",
                    f"FILES ({len(files)}):",
                ]

                output.extend(
                    f"{i}. {path}"
                    for i, path in enumerate(files, 1)
                )

                output.extend([
                    "",
                    f"FOLDERS ({len(folders)}):",
                ])

                output.extend(
                    f"{i}. {path}"
                    for i, path in enumerate(folders, 1)
                )

                return "\n".join(output)

            if lower.startswith("find "):
                query = text[len("find "):].strip()

                if not query:
                    return "Please specify a filename to search for."

                roots = self.config.get("search_roots", [])

                results = search_files(query, roots)

                if not results:
                    return (
                        f"I couldn't find a filename containing '{query}'.\n"
                        "Check your configured IRIS search locations "
                        "or try 'find all <name>'."
                    )

                return (
                    f"I found {len(results)} matching files:\n\n"
                    + "\n".join(
                        f"{i}. {path}"
                        for i, path in enumerate(results, 1)
                    )
                )

            # --------------------------------------------------
            # SCOUT: READ-ONLY INTELLIGENCE
            # --------------------------------------------------

            if lower.startswith("scout "):
                return self._handle_scout(text)

            # --------------------------------------------------
            # CHROME
            # --------------------------------------------------

            if lower == "open chrome" or lower.startswith("open chrome "):

                target = text[len("open chrome"):].strip()

                prefixes = (
                    "and search for ",
                    "and search ",
                    "and go to ",
                    "and navigate to ",
                    "search for ",
                    "search ",
                    "go to ",
                    "navigate to ",
                )

                for prefix in prefixes:
                    if target.casefold().startswith(prefix):
                        target = target[len(prefix):].strip()
                        break

                if not target:
                    ok, message = launch_chrome()
                    return message

                if target.casefold().startswith(
                    ("https://", "http://")
                ):
                    url = target

                elif "." in target and " " not in target:
                    url = "https://" + target

                else:
                    url = (
                        "https://www.google.com/search?"
                        + urlencode({"q": target})
                    )

                ok, message = launch_chrome(url)

                return message

            # --------------------------------------------------
            # OPEN FILES AND KNOWN FOLDERS
            # --------------------------------------------------

            if lower.startswith("open "):
                target = text[len("open "):].strip().strip('"')

                known_folders = {
                    "desktop",
                    "documents",
                    "downloads",
                    "pictures",
                    "music",
                    "videos",
                }

                if target.casefold() in known_folders:
                    ok, message = open_known_folder(target)
                    return message

                # A supplied full path can be opened directly.
                if Path(target).exists():
                    ok, message = open_path(target)
                    return message

                # Understand commands such as:
                # open folder Wildquest
                # open file attachment letter
                # open Wildquest folder
                # open attachment letter file

                target_lower = target.casefold()
                search_type = "both"

                if target_lower.startswith("folder "):
                    search_type = "folder"
                    target = target[7:].strip()

                elif target_lower.startswith("file "):
                    search_type = "file"
                    target = target[5:].strip()

                elif re.search(r"\s+folders?$", target_lower):
                    search_type = "folder"
                    target = re.sub(
                        r"\s+folders?$",
                        "",
                        target,
                        flags=re.IGNORECASE,
                    ).strip()

                elif re.search(r"\s+files?$", target_lower):
                    search_type = "file"
                    target = re.sub(
                        r"\s+files?$",
                        "",
                        target,
                        flags=re.IGNORECASE,
                    ).strip()

                if not target:
                    return "Please specify the name of the file or folder."

                roots = self.config.get("search_roots", [])

                if search_type == "folder":
                    results = {
                        "folders": search_folders(target, roots),
                        "files": [],
                    }

                elif search_type == "file":
                    results = {
                        "files": search_files(target, roots),
                        "folders": [],
                    }

                else:
                    results = search_everything(target, roots)

                matches = results["folders"] + results["files"]

                if not matches:
                    return f"I couldn't find a file or folder named '{target}'."

                if len(matches) > 1:
                    return (
                        f"I found {len(matches)} possible matches. "
                        "I won't open one without knowing which you mean:\n\n"
                        + "\n".join(
                            f"{index}. {path}"
                            for index, path in enumerate(matches, 1)
                        )
                        + "\n\nSay 'open' followed by the full path of your choice."
                    )

                selected_path = matches[0]
                ok, message = open_path(str(selected_path))
                return message

            # --------------------------------------------------
            # WINDOWS APPLICATIONS
            # --------------------------------------------------

            if lower.startswith("launch "):
                app_name = text[len("launch "):].strip()

                ok, message = launch_app(app_name)

                return message

            if lower == "status":
                return system_status()

            # --------------------------------------------------
            # OPTIONAL LOCAL AI
            # --------------------------------------------------

            if lower.startswith("ask "):

                question = text[len("ask "):].strip()

                if not question:
                    return "Please provide a question."

                if not self.config.get("ollama_enabled", False):
                    return (
                        "Local AI chat is not enabled yet. You can still "
                        "use IRIS's built-in file, memory, Scout and "
                        "Windows commands. Follow the Ollama setup "
                        "instructions in README.md to enable AI chat."
                    )

                return ask_ollama(
                    question,
                    self.config.get(
                        "ollama_model",
                        "qwen2.5:1.5b"
                    )
                )

            # --------------------------------------------------
            # UNKNOWN COMMAND
            # --------------------------------------------------

            return (
                "I don't recognize that command yet. "
                "Type 'help' to see what IRIS can do."
            )

        except Exception as exc:

            return (
                "IRIS encountered an error while processing "
                "that command: "
                f"{type(exc).__name__}: {exc}"
            )

    # ==========================================================
    # SCOUT ROUTER
    # ==========================================================

    def _handle_scout(self, text):
        """
        Route read-only intelligence requests to Scout.

        Scout may search, inspect and collect information.
        It must never modify files or execute system commands.
        """

        parts = text.split(maxsplit=2)

        if len(parts) < 2:
            return (
                "Please specify a Scout operation.\n"
                "Use 'scout find', 'scout search', "
                "'scout read', 'scout inspect', "
                "'scout web', 'scout research', "
                "'scout extract' or 'scout code'."
            )

        operation = parts[1].casefold()
        argument = parts[2].strip() if len(parts) > 2 else ""

        if not argument:
            return (
                f"Please provide a search term or path "
                f"for 'scout {operation}'."
            )

        if operation == "find":
            return self.scout.find_files(argument)

        if operation == "search":
            return self.scout.search_inside_files(argument)

        if operation == "read":
            path = argument.strip().strip('"')
            return self.scout.inspect_file(path)

        if operation == "inspect":
            path = argument.strip().strip('"')
            return self.scout.inspect_project(path)

        if operation == "web":
            return self.scout.search_internet(argument)

        if operation == "research":
            return self.scout.research_topic(argument)

        if operation == "extract":
            return self.scout.read_webpage(argument)

        if operation == "code":
            return self.scout.research_programming(argument)

        return (
            f"Unknown Scout operation: {operation}\n"
            "Available operations:\n"
            "  find      - Find local files\n"
            "  search    - Search inside local files\n"
            "  read      - Read a permitted text file\n"
            "  inspect   - Inspect a project folder\n"
            "  web       - Search the internet\n"
            "  research  - Research a topic and extract sources\n"
            "  extract   - Extract webpage content\n"
            "  code      - Research programming topics"
        )