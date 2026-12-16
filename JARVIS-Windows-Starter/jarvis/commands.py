
from .file_tools import search_files, open_path, open_known_folder
from .windows_tools import launch_app, launch_chrome, system_status
from .ai import ask_ollama
from .agents.scout.scout import Scout
from urllib.parse import urlencode
HELP = """IRIS COMMAND GUIDE

General:
  help                         Show this help
  remember <something>         Save a note in IRIS memory
  recall [keyword]             Recall saved notes
  status                       Show basic IRIS status

File commands:
  find <filename or part>      Search filenames
  open <full path>             Open a file or folder
  open downloads               Open your Downloads folder
  open documents               Open your Documents folder
  open desktop                 Open your Desktop
  open chrome                  Open Google Chrome
  open chrome <URL>            Open Chrome at a website

Scout intelligence:
  scout find <filename>        Find project files
  scout search <keyword>       Search inside project files
  scout read "<full path>"     Read a permitted text file
  scout inspect "<folder>"     Inspect a project structure
  scout web <question>         Search the internet
  scout research <topic>       Investigate a topic and extract sources
  scout extract <URL>          Read a webpage

Windows:
  launch vscode                Open Visual Studio Code
  launch notepad               Open Notepad
  launch calculator            Open Calculator

AI:
  ask <question>               Ask the optional local Ollama model

Examples:
  remember My MATCHDAY backend uses Express and Firebase.
  recall MATCHDAY
  find attachment report
  scout find main.py
  scout search firebase
  scout inspect "C:\\Users\\HP\\Downloads\\FEDIBO-Project"
  open downloads
  ask Explain what an API is in simple terms
"""


class CommandRouter:
    def __init__(self, memory, config):
        self.memory = memory
        self.config = config
        self.scout = Scout(config)

    @staticmethod
    def is_background_command(raw):
        """Commands that may take long enough to need a worker thread."""
        lower = raw.strip().casefold()

        return (
            lower.startswith("scout ")
            or lower.startswith("ask ")
        )

    def handle(self, raw):
        text = raw.strip()

        if not text:
            return "Please type a command."

        lower = text.casefold()

        try:
            if lower in {"help", "commands"}:
                return HELP

            if lower.startswith("remember "):
                note = text[9:].strip()

                if not note:
                    return "Tell me what you want IRIS to remember."

                stamp = self.memory.remember(note)
                return f"I saved that in local IRIS memory at {stamp}."

            if lower == "recall" or lower.startswith("recall "):
                keyword = text[6:].strip() or None
                notes = self.memory.recall(keyword)

                if not notes:
                    return "I couldn't find any saved notes matching that."

                return "\n".join(
                    f"{i}. {note}\n   Saved: {created}"
                    for i, (note_id, note, created) in enumerate(notes, 1)
                )

            if lower.startswith("find "):
                query = text[5:].strip()
                results = search_files(
                    query, self.config["search_roots"]
                )

                if not results:
                    return (
                        f"I couldn't find a filename containing '{query}'. "
                        "Currently I search Desktop, Documents and Downloads."
                    )

                return "I found these files:\n\n" + "\n".join(
                    f"{i}. {path}"
                    for i, path in enumerate(results, 1)
                )

            if lower.startswith("scout "):
                return self._handle_scout(text)

            
            if lower.startswith("open chrome"):
                target = text[len("open chrome"):].strip()

                # Understand different ways of requesting navigation.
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

                # A URL means navigate directly to that website.
                if target.casefold().startswith(("https://", "http://")):
                    url = target

                # A domain without a scheme is treated as a website.
                elif "." in target and " " not in target:
                    url = "https://" + target

                # Ordinary words mean perform a Google search.
                else:
                    url = (
                        "https://www.google.com/search?"
                        + urlencode({"q": target})
                    )

                ok, message = launch_chrome(url)
                return message

            if lower.startswith("open "):
                target = text[5:].strip()

                if target.casefold() in {
                    "desktop", "documents", "downloads"
                }:
                    ok, message = open_known_folder(target)
                else:
                    ok, message = open_path(target)

                return message


            if lower.startswith("launch "):
                ok, message = launch_app(text[7:])
                return message

            if lower == "status":
                return system_status()

            if lower.startswith("ask "):
                if not self.config.get("ollama_enabled", False):
                    return (
                        "Local AI chat is not enabled yet. You can still use "
                        "IRIS's built-in file, memory, Scout and Windows "
                        "commands. Follow the Ollama setup instructions "
                        "in README.md to enable AI chat."
                    )

                return ask_ollama(
                    text[4:].strip(),
                    self.config["ollama_model"]
                )

            return (
                "I don't recognize that command yet. Type 'help' "
                "to see what IRIS can do."
            )

        except Exception as exc:
            return (
                "IRIS encountered an error while processing that command: "
                f"{type(exc).__name__}: {exc}"
            )

    def _handle_scout(self, text):
        """Route read-only intelligence requests to Scout."""
        parts = text.split(maxsplit=2)

        if len(parts) < 2:
            return (
                "Please specify a Scout operation. "
                "Use 'scout find', 'scout search', "
                "'scout read' or 'scout inspect'."
            )

        operation = parts[1].casefold()
        argument = parts[2].strip() if len(parts) > 2 else ""

        if not argument:
            return f"Please provide a search term or path for 'scout {operation}'."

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

        return (
            f"Unknown Scout operation: {operation}\n"
            "Available operations: find, search, read, inspect, web."
        )
