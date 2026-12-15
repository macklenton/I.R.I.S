import sqlite3
from datetime import datetime
from .config import DB_PATH

class Memory:
    def __init__(self):
        self.db = sqlite3.connect(DB_PATH)
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                note TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        self.db.commit()

    def remember(self, note):
        stamp = datetime.now().astimezone().isoformat(timespec="seconds")
        self.db.execute(
            "INSERT INTO notes(note, created_at) VALUES (?, ?)",
            (note.strip(), stamp)
        )
        self.db.commit()
        return stamp

    def recall(self, keyword=None, limit=20):
        if keyword:
            rows = self.db.execute(
                "SELECT id, note, created_at FROM notes "
                "WHERE note LIKE ? ORDER BY id DESC LIMIT ?",
                (f"%{keyword}%", limit)
            ).fetchall()
        else:
            rows = self.db.execute(
                "SELECT id, note, created_at FROM notes "
                "ORDER BY id DESC LIMIT ?",
                (limit,)
            ).fetchall()
        return rows

    def close(self):
        self.db.close()
