
import threading
import tkinter as tk
from datetime import datetime

from .config import load_config
from .memory import Memory
from .commands import CommandRouter

BG = "#090D14"
PANEL = "#111A27"
TEXT = "#E8EEF7"
MUTED = "#91A0B5"
ACCENT = "#A3E635"
BLUE = "#60A5FA"


class IrisApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("IRIS | Integrated Reasoning & Intelligence System")
        self.root.geometry("920x680")
        self.root.minsize(720, 540)
        self.root.configure(bg=BG)

        self.config = load_config()
        self.memory = Memory()
        self.router = CommandRouter(self.memory, self.config)

        self.busy = False
        self.closing = False

        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.close)

        self.write_message(
            "IRIS",
            "Systems online. I am IRIS — Integrated Reasoning & "
            "Intelligence System. Type 'help' to see what I can do."
        )

    def _build_ui(self):
        header = tk.Frame(
            self.root, bg=PANEL, padx=22, pady=16
        )
        header.pack(fill="x")

        title = tk.Label(
            header,
            text="I.R.I.S",
            bg=PANEL,
            fg=ACCENT,
            font=("Segoe UI", 19, "bold")
        )
        title.pack(side="left")

        tk.Label(
            header,
            text="INTEGRATED REASONING & INTELLIGENCE SYSTEM",
            bg=PANEL,
            fg=MUTED,
            font=("Segoe UI", 8)
        ).pack(side="left", padx=16, pady=(7, 0))

        tk.Label(
            header,
            text="● LOCAL MODE",
            bg=PANEL,
            fg=ACCENT,
            font=("Segoe UI", 9, "bold")
        ).pack(side="right", pady=(7, 0))

        body = tk.Frame(
            self.root, bg=BG, padx=20, pady=18
        )
        body.pack(fill="both", expand=True)

        self.chat = tk.Text(
            body,
            bg="#0D1420",
            fg=TEXT,
            insertbackground=TEXT,
            font=("Consolas", 10),
            wrap="word",
            relief="flat",
            padx=16,
            pady=14,
            state="disabled"
        )
        self.chat.pack(fill="both", expand=True)

        self.chat.tag_configure(
            "iris",
            foreground=ACCENT,
            font=("Segoe UI", 10, "bold")
        )
        self.chat.tag_configure(
            "you",
            foreground=BLUE,
            font=("Segoe UI", 10, "bold")
        )
        self.chat.tag_configure("body", foreground=TEXT)
        self.chat.tag_configure(
            "time",
            foreground=MUTED,
            font=("Segoe UI", 8)
        )

        bottom = tk.Frame(body, bg=BG)
        bottom.pack(fill="x", pady=(14, 0))

        self.entry = tk.Entry(
            bottom,
            bg=PANEL,
            fg=TEXT,
            insertbackground=TEXT,
            relief="flat",
            font=("Segoe UI", 11),
            borderwidth=0
        )
        self.entry.pack(
            side="left",
            fill="x",
            expand=True,
            ipady=12,
            padx=(0, 10)
        )
        self.entry.bind("<Return>", lambda event: self.send())
        self.entry.focus_set()

        self.send_button = tk.Button(
            bottom,
            text="SEND",
            command=self.send,
            bg=ACCENT,
            fg="#111827",
            activebackground="#BEF264",
            activeforeground="#111827",
            relief="flat",
            font=("Segoe UI", 9, "bold"),
            padx=22,
            pady=11,
            cursor="hand2"
        )
        self.send_button.pack(side="right")

        tk.Label(
            body,
            text=(
                "Local memory is stored on this laptop. "
                "Scout is read-only. Sensitive files are restricted."
            ),
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 8)
        ).pack(anchor="w", pady=(10, 0))

    def write_message(self, speaker, message):
        self.chat.configure(state="normal")

        tag = "you" if speaker == "YOU" else "iris"
        now = datetime.now().strftime("%H:%M")

        self.chat.insert("end", f"{speaker}  ", tag)
        self.chat.insert("end", f"{now}\n", "time")
        self.chat.insert("end", f"{message}\n\n", "body")

        self.chat.configure(state="disabled")
        self.chat.see("end")

    def send(self):
        if self.busy or self.closing:
            return

        command = self.entry.get().strip()

        if not command:
            return

        self.entry.delete(0, "end")
        self.write_message("YOU", command)

        if self.router.is_background_command(command):
            self.busy = True
            self.send_button.configure(
                state="disabled",
                text="WORKING..."
            )
            self.entry.configure(state="disabled")

            if command.casefold().startswith("scout "):
                self.write_message(
                    "IRIS",
                    "Scout is analysing your request..."
                )
            else:
                self.write_message(
                    "IRIS",
                    "Processing your request locally..."
                )

            thread = threading.Thread(
                target=self._run_background_command,
                args=(command,),
                daemon=True
            )
            thread.start()

        else:
            result = self.router.handle(command)
            self.write_message("IRIS", result)

    def _run_background_command(self, command):
        try:
            result = self.router.handle(command)
        except Exception as exc:
            result = (
                "The background operation failed: "
                f"{type(exc).__name__}: {exc}"
            )

        if self.closing:
            return

        try:
            self.root.after(
                0,
                lambda: self._complete_background_command(result)
            )
        except (RuntimeError, tk.TclError):
            pass

    def _complete_background_command(self, result):
        if self.closing:
            return

        self.write_message("IRIS", result)

        self.busy = False
        self.send_button.configure(
            state="normal",
            text="SEND"
        )
        self.entry.configure(state="normal")
        self.entry.focus_set()

    def run(self):
        self.root.mainloop()

    def close(self):
        self.closing = True
        self.memory.close()
        self.root.destroy()


# Backward compatibility with the existing main.py import.
JarvisApp = IrisApp
