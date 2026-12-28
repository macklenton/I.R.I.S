
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timezone

from ..config import DB_PATH


class ConversationStore:
    """Persistent conversation and context storage for IRIS."""

    def __init__(self):
        self._initialize_database()

    @staticmethod
    def _timestamp():
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    @contextmanager
    def _connection(self):
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)

        with closing(
            sqlite3.connect(str(DB_PATH), timeout=10)
        ) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA busy_timeout = 10000")
            db.execute("PRAGMA foreign_keys = ON")

            with db:
                yield db

    def _initialize_database(self):
        with self._connection() as db:
            db.execute("PRAGMA journal_mode = WAL")

            db.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL DEFAULT 'New conversation',
                    status TEXT NOT NULL DEFAULT 'active'
                        CHECK(status IN ('active', 'archived')),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS conversation_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id INTEGER NOT NULL,
                    role TEXT NOT NULL
                        CHECK(role IN ('user', 'assistant')),
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(conversation_id)
                        REFERENCES conversations(id)
                        ON DELETE CASCADE
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS conversation_context (
                    conversation_id INTEGER PRIMARY KEY,
                    summary TEXT NOT NULL DEFAULT '',
                    decisions_json TEXT NOT NULL DEFAULT '[]',
                    tasks_json TEXT NOT NULL DEFAULT '[]',
                    version INTEGER NOT NULL DEFAULT 1,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(conversation_id)
                        REFERENCES conversations(id)
                        ON DELETE CASCADE
                )
            """)

            db.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_conversations_status_updated
                ON conversations(status, updated_at)
            """)

            db.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_conversation_messages_thread
                ON conversation_messages(conversation_id, id)
            """)

    @staticmethod
    def _conversation_dict(row):
        return dict(row) if row else None

    def create_conversation(self, title="New conversation"):
        title = str(title).strip()[:120]

        if not title:
            title = "New conversation"

        timestamp = self._timestamp()

        with self._connection() as db:
            cursor = db.execute("""
                INSERT INTO conversations (
                    title, created_at, updated_at
                )
                VALUES (?, ?, ?)
            """, (title, timestamp, timestamp))

            conversation_id = cursor.lastrowid

            db.execute("""
                INSERT INTO conversation_context (
                    conversation_id, updated_at
                )
                VALUES (?, ?)
            """, (conversation_id, timestamp))

            row = db.execute("""
                SELECT * FROM conversations WHERE id = ?
            """, (conversation_id,)).fetchone()

            return self._conversation_dict(row)

    def list_conversations(self, include_archived=False, limit=100):
        limit = max(1, min(int(limit), 200))

        with self._connection() as db:
            if include_archived:
                rows = db.execute("""
                    SELECT
                        c.*,
                        COUNT(m.id) AS message_count,
                        SUBSTR(cxt.summary, 1, 500) AS summary
                    FROM conversations c
                    LEFT JOIN conversation_messages m
                        ON m.conversation_id = c.id
                    LEFT JOIN conversation_context cxt
                        ON cxt.conversation_id = c.id
                    GROUP BY c.id
                    ORDER BY c.updated_at DESC
                    LIMIT ?
                """, (limit,)).fetchall()
            else:
                rows = db.execute("""
                    SELECT
                        c.*,
                        COUNT(m.id) AS message_count,
                        SUBSTR(cxt.summary, 1, 500) AS summary
                    FROM conversations c
                    LEFT JOIN conversation_messages m
                        ON m.conversation_id = c.id
                    LEFT JOIN conversation_context cxt
                        ON cxt.conversation_id = c.id
                    WHERE c.status = 'active'
                    GROUP BY c.id
                    ORDER BY c.updated_at DESC
                    LIMIT ?
                """, (limit,)).fetchall()

            return [dict(row) for row in rows]

    def get_conversation(self, conversation_id):
        with self._connection() as db:
            conversation = db.execute("""
                SELECT * FROM conversations
                WHERE id = ?
            """, (conversation_id,)).fetchone()

            if not conversation:
                return None

            messages = db.execute("""
                SELECT id, role, content, created_at
                FROM conversation_messages
                WHERE conversation_id = ?
                ORDER BY id ASC
            """, (conversation_id,)).fetchall()

            context = db.execute("""
                SELECT summary, decisions_json, tasks_json,
                       version, updated_at
                FROM conversation_context
                WHERE conversation_id = ?
            """, (conversation_id,)).fetchone()

            result = dict(conversation)
            result["messages"] = [dict(row) for row in messages]
            result["context"] = dict(context) if context else None

            return result

    def add_message(self, conversation_id, role, content):
        if role not in ("user", "assistant"):
            raise ValueError("Invalid conversation message role.")

        if not isinstance(content, str) or not content.strip():
            raise ValueError("Message content cannot be empty.")

        content = content.strip()

        if len(content) > 10000:
            raise ValueError("Message exceeds the 10,000 character limit.")

        timestamp = self._timestamp()

        with self._connection() as db:
            conversation = db.execute("""
                SELECT id, title, status
                FROM conversations
                WHERE id = ?
            """, (conversation_id,)).fetchone()

            if not conversation:
                raise ValueError("Conversation not found.")

            if conversation["status"] != "active":
                raise ValueError("This conversation is archived.")

            cursor = db.execute("""
                INSERT INTO conversation_messages (
                    conversation_id, role, content, created_at
                )
                VALUES (?, ?, ?, ?)
            """, (conversation_id, role, content, timestamp))

            if (
                role == "user"
                and conversation["title"] == "New conversation"
            ):
                title = " ".join(content.split())

                if len(title) > 80:
                    title = title[:77].rstrip() + "..."

                db.execute("""
                    UPDATE conversations
                    SET title = ?, updated_at = ?
                    WHERE id = ?
                """, (title, timestamp, conversation_id))
            else:
                db.execute("""
                    UPDATE conversations
                    SET updated_at = ?
                    WHERE id = ?
                """, (timestamp, conversation_id))

            return {
                "id": cursor.lastrowid,
                "conversation_id": conversation_id,
                "role": role,
                "content": content,
                "created_at": timestamp,
            }

    
    def add_exchange(
        self,
        conversation_id,
        user_content,
        assistant_content,
    ):
        """Save a completed user/assistant exchange atomically."""

        messages = {
            "user": user_content,
            "assistant": assistant_content,
        }

        for role, content in messages.items():
            if not isinstance(content, str) or not content.strip():
                raise ValueError(
                    f"{role.capitalize()} message cannot be empty."
                )

            if len(content.strip()) > 10000:
                raise ValueError(
                    f"{role.capitalize()} message exceeds "
                    "the 10,000 character limit."
                )

        user_content = user_content.strip()
        assistant_content = assistant_content.strip()

        timestamp = self._timestamp()

        with self._connection() as db:
            conversation = db.execute("""
                SELECT id, title, status
                FROM conversations
                WHERE id = ?
            """, (conversation_id,)).fetchone()

            if not conversation:
                raise ValueError("Conversation not found.")

            if conversation["status"] != "active":
                raise ValueError("This conversation is archived.")

            user_cursor = db.execute("""
                INSERT INTO conversation_messages (
                    conversation_id, role, content, created_at
                )
                VALUES (?, 'user', ?, ?)
            """, (
                conversation_id,
                user_content,
                timestamp,
            ))

            assistant_cursor = db.execute("""
                INSERT INTO conversation_messages (
                    conversation_id, role, content, created_at
                )
                VALUES (?, 'assistant', ?, ?)
            """, (
                conversation_id,
                assistant_content,
                timestamp,
            ))

            title = conversation["title"]

            if title == "New conversation":
                title = " ".join(user_content.split())

                if len(title) > 80:
                    title = title[:77].rstrip() + "..."

            db.execute("""
                UPDATE conversations
                SET title = ?, updated_at = ?
                WHERE id = ?
            """, (
                title,
                timestamp,
                conversation_id,
            ))

            return {
                "user_message": {
                    "id": user_cursor.lastrowid,
                    "conversation_id": conversation_id,
                    "role": "user",
                    "content": user_content,
                    "created_at": timestamp,
                },
                "assistant_message": {
                    "id": assistant_cursor.lastrowid,
                    "conversation_id": conversation_id,
                    "role": "assistant",
                    "content": assistant_content,
                    "created_at": timestamp,
                },
            }


    def rename_conversation(self, conversation_id, title):
        if not isinstance(title, str) or not title.strip():
            raise ValueError("Conversation title cannot be empty.")

        title = title.strip()[:120]

        with self._connection() as db:
            cursor = db.execute("""
                UPDATE conversations
                SET title = ?, updated_at = ?
                WHERE id = ? AND status = 'active'
            """, (title, self._timestamp(), conversation_id))

            if cursor.rowcount == 0:
                return None

            row = db.execute("""
                SELECT * FROM conversations WHERE id = ?
            """, (conversation_id,)).fetchone()

            return self._conversation_dict(row)

    def archive_conversation(self, conversation_id):
        with self._connection() as db:
            cursor = db.execute("""
                UPDATE conversations
                SET status = 'archived', updated_at = ?
                WHERE id = ? AND status = 'active'
            """, (self._timestamp(), conversation_id))

            return cursor.rowcount > 0

    def search_conversations(self, query, limit=50):
        if not isinstance(query, str) or not query.strip():
            return []

        query = query.strip()
        limit = max(1, min(int(limit), 100))
        pattern = f"%{query}%"

        with self._connection() as db:
            rows = db.execute("""
                SELECT DISTINCT c.*
                FROM conversations c
                LEFT JOIN conversation_messages m
                    ON m.conversation_id = c.id
                WHERE c.status = 'active'
                  AND (
                      c.title LIKE ?
                      OR m.content LIKE ?
                  )
                ORDER BY c.updated_at DESC
                LIMIT ?
            """, (pattern, pattern, limit)).fetchall()

            return [dict(row) for row in rows]

    def update_context(
        self,
        conversation_id,
        summary,
        decisions_json="[]",
        tasks_json="[]",
    ):
        import json

        if not isinstance(summary, str):
            raise ValueError("Summary must be text.")

        decisions = json.loads(decisions_json)
        tasks = json.loads(tasks_json)

        if not isinstance(decisions, list) or not isinstance(tasks, list):
            raise ValueError("Decisions and tasks must be JSON arrays.")

        timestamp = self._timestamp()

        with self._connection() as db:
            exists = db.execute("""
                SELECT id FROM conversations WHERE id = ?
            """, (conversation_id,)).fetchone()

            if not exists:
                return None

            db.execute("""
                INSERT INTO conversation_context (
                    conversation_id, summary, decisions_json,
                    tasks_json, updated_at
                )
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(conversation_id) DO UPDATE SET
                    summary = excluded.summary,
                    decisions_json = excluded.decisions_json,
                    tasks_json = excluded.tasks_json,
                    version = conversation_context.version + 1,
                    updated_at = excluded.updated_at
            """, (
                conversation_id,
                summary,
                json.dumps(decisions),
                json.dumps(tasks),
                timestamp,
            ))

            return True
