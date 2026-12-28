import re
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime

from .config import DB_PATH


class Memory:
    """
    Persistent local memory for IRIS.

    Legacy notes remain supported.
    Structured memories are stored separately.
    Each operation uses its own SQLite connection so
    different application threads do not share connections.
    """

    CATEGORIES = {
        "profile",
        "project",
        "application",
        "preference",
        "knowledge",
        "workflow",
    }

    SOURCES = {
        "explicit",
        "confirmed",
    }

    def __init__(self):
        self._initialize_database()

    @staticmethod
    def _timestamp():
        return datetime.now().astimezone().isoformat(timespec="seconds")

    @contextmanager
    def _connection(self):
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)

        with closing(
            sqlite3.connect(
                str(DB_PATH),
                timeout=10,
            )
        ) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA busy_timeout = 10000")
            db.execute("PRAGMA foreign_keys = ON")

            with db:
                yield db

    def _initialize_database(self):
        with self._connection() as db:
            # Preserve the original notes table.
            db.execute("""
                CREATE TABLE IF NOT EXISTS notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    note TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)

            # Structured long-term memory.
            db.execute("""
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    source TEXT NOT NULL DEFAULT 'explicit',
                    status TEXT NOT NULL DEFAULT 'active',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

            db.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_memories_category_status
                ON memories(category, status)
            """)

            db.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_memories_title
                ON memories(title)
            """)

    # --------------------------------------------------
    # LEGACY NOTES
    # --------------------------------------------------

    def remember(self, note):
        note = str(note).strip()

        if not note:
            raise ValueError("A memory note cannot be empty.")

        stamp = self._timestamp()

        with self._connection() as db:
            db.execute(
                """
                INSERT INTO notes(note, created_at)
                VALUES (?, ?)
                """,
                (note, stamp),
            )

        return stamp

    def recall(self, keyword=None, limit=20):
        limit = max(1, min(int(limit), 100))

        with self._connection() as db:
            if keyword:
                rows = db.execute(
                    """
                    SELECT id, note, created_at
                    FROM notes
                    WHERE note LIKE ?
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (f"%{keyword}%", limit),
                ).fetchall()

            else:
                rows = db.execute(
                    """
                    SELECT id, note, created_at
                    FROM notes
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()

        # Preserve the original tuple format used by commands.py.
        return [
            (row["id"], row["note"], row["created_at"])
            for row in rows
        ]

    # --------------------------------------------------
    # STRUCTURED MEMORY
    # --------------------------------------------------

    @staticmethod
    def _memory_dict(row):
        if row is None:
            return None

        return {
            "id": row["id"],
            "category": row["category"],
            "title": row["title"],
            "content": row["content"],
            "source": row["source"],
            "status": row["status"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    @classmethod
    def _validate_category(cls, category):
        category = str(category).strip().casefold()

        if category not in cls.CATEGORIES:
            raise ValueError(
                "Invalid memory category. Allowed categories: "
                + ", ".join(sorted(cls.CATEGORIES))
            )

        return category

    @classmethod
    def _validate_source(cls, source):
        source = str(source).strip().casefold()

        if source not in cls.SOURCES:
            raise ValueError(
                "Memory source must be explicit or confirmed."
            )

        return source

    def save_memory(
        self,
        category,
        title,
        content,
        source="explicit",
    ):
        category = self._validate_category(category)
        source = self._validate_source(source)

        title = str(title).strip()
        content = str(content).strip()

        if not title:
            raise ValueError("Memory title cannot be empty.")

        if not content:
            raise ValueError("Memory content cannot be empty.")

        if len(title) > 200:
            raise ValueError("Memory title is too long.")

        if len(content) > 10000:
            raise ValueError("Memory content is too long.")

        stamp = self._timestamp()

        with self._connection() as db:
            cursor = db.execute(
                """
                INSERT INTO memories (
                    category,
                    title,
                    content,
                    source,
                    status,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, 'active', ?, ?)
                """,
                (
                    category,
                    title,
                    content,
                    source,
                    stamp,
                    stamp,
                ),
            )

            memory_id = cursor.lastrowid

            row = db.execute(
                """
                SELECT *
                FROM memories
                WHERE id = ?
                """,
                (memory_id,),
            ).fetchone()

        return self._memory_dict(row)

    def get_memory(self, memory_id):
        with self._connection() as db:
            row = db.execute(
                """
                SELECT *
                FROM memories
                WHERE id = ?
                """,
                (int(memory_id),),
            ).fetchone()

        return self._memory_dict(row)

    def search_memories(
        self,
        query=None,
        category=None,
        include_archived=False,
        limit=50,
    ):
        limit = max(1, min(int(limit), 100))

        conditions = []
        parameters = []

        if not include_archived:
            conditions.append("status = 'active'")

        if category:
            category = self._validate_category(category)
            conditions.append("category = ?")
            parameters.append(category)

        relevance_sql = "0"
        score_parameters = []

        if query is not None:
            query = str(query).strip()

            if query:
                # Extract unique searchable words.
                tokens = list(dict.fromkeys(
                    re.findall(r"[^\W_]+", query.casefold())
                ))

                # Avoid excessively broad database searches.
                tokens = tokens[:12]

                if not tokens:
                    return []

                # A memory matches when at least one search term
                # appears in its title or content.
                token_conditions = []
                score_parts = []
                score_parameters = []

                for token in tokens:
                    pattern = f"%{token}%"

                    token_conditions.append(
                        "(title LIKE ? OR content LIKE ?)"
                    )
                    parameters.extend([pattern, pattern])

                    # A title match receives more weight than
                    # a content-only match.
                    score_parts.append("""
                        CASE
                            WHEN title LIKE ? THEN 3
                            WHEN content LIKE ? THEN 1
                            ELSE 0
                        END
                    """)

                    score_parameters.extend([
                        pattern,
                        pattern,
                    ])

                conditions.append(
                    "(" + " OR ".join(token_conditions) + ")"
                )

                relevance_sql = (
                    "(" + " + ".join(score_parts) + ")"
                )

                # Exact phrase matches receive an additional boost.
                phrase_pattern = f"%{query}%"

                relevance_sql += """
                    + CASE
                        WHEN title LIKE ? THEN 5
                        WHEN content LIKE ? THEN 3
                        ELSE 0
                      END
                """

                score_parameters.extend([
                    phrase_pattern,
                    phrase_pattern,
                ])

        sql = f"""
            SELECT *,
                {relevance_sql} AS relevance
            FROM memories
        """

        if conditions:
            sql += " WHERE " + " AND ".join(conditions)

        sql += """
            ORDER BY relevance DESC, updated_at DESC, id DESC
            LIMIT ?
        """

        # Score parameters appear in SELECT before WHERE parameters.
        final_parameters = (
            score_parameters
            + parameters
            + [limit]
        )

        with self._connection() as db:
            rows = db.execute(
                sql,
                final_parameters,
            ).fetchall()

        return [
            self._memory_dict(row)
            for row in rows
        ]

    def update_memory(
        self,
        memory_id,
        category=None,
        title=None,
        content=None,
        source=None,
    ):
        memory_id = int(memory_id)

        updates = []
        parameters = []

        if category is not None:
            updates.append("category = ?")
            parameters.append(
                self._validate_category(category)
            )

        if title is not None:
            title = str(title).strip()

            if not title or len(title) > 200:
                raise ValueError("Invalid memory title.")

            updates.append("title = ?")
            parameters.append(title)

        if content is not None:
            content = str(content).strip()

            if not content or len(content) > 10000:
                raise ValueError("Invalid memory content.")

            updates.append("content = ?")
            parameters.append(content)

        if source is not None:
            updates.append("source = ?")
            parameters.append(
                self._validate_source(source)
            )

        if not updates:
            raise ValueError("No memory changes were supplied.")

        updates.append("updated_at = ?")
        parameters.append(self._timestamp())

        parameters.append(memory_id)

        with self._connection() as db:
            cursor = db.execute(
                f"""
                UPDATE memories
                SET {", ".join(updates)}
                WHERE id = ? AND status = 'active'
                """,
                parameters,
            )

            if cursor.rowcount == 0:
                return None

            row = db.execute(
                """
                SELECT *
                FROM memories
                WHERE id = ?
                """,
                (memory_id,),
            ).fetchone()

        return self._memory_dict(row)

    def archive_memory(self, memory_id):
        """
        Soft-delete a memory.

        Archived records remain in SQLite but are excluded
        from normal searches and recall.
        """

        stamp = self._timestamp()

        with self._connection() as db:
            cursor = db.execute(
                """
                UPDATE memories
                SET status = 'archived',
                    updated_at = ?
                WHERE id = ? AND status = 'active'
                """,
                (stamp, int(memory_id)),
            )

        return cursor.rowcount > 0

    def close(self):
        """
        Kept for compatibility with the existing desktop app.

        Connections are now opened and closed per operation.
        """
        return None