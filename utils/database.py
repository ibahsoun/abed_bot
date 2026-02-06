"""
Database operations for storing messages and tracking summaries.
Supports SQLite (default) and PostgreSQL.
"""

import logging
from typing import List, Union, Any

logger = logging.getLogger(__name__)

# Optional PostgreSQL driver
try:
    import psycopg2
    from psycopg2 import extras as pg_extras
    HAS_PSYCOPG2 = True
except ImportError:
    HAS_PSYCOPG2 = False

import sqlite3


def _normalize_config(path_or_config: Union[str, dict]) -> tuple:
    """Return (backend, connection_arg). backend is 'sqlite' or 'postgres'.
    For postgres, connection_arg is (url_without_query, schema_or_none).
    """
    if isinstance(path_or_config, str):
        return "sqlite", path_or_config
    cfg = path_or_config or {}
    url = (cfg.get("url") or "").strip()
    if url.lower().startswith("postgresql://") or url.lower().startswith("postgres://"):
        if not HAS_PSYCOPG2:
            raise RuntimeError("PostgreSQL URL configured but psycopg2 not installed. Run: pip install psycopg2-binary")
        # psycopg2 does not support ?schema= in the URI; strip query and apply schema after connect
        base_url = url.split("?")[0]
        schema = None
        if "?" in url:
            from urllib.parse import parse_qs, urlparse
            parsed = urlparse(url)
            qs = parse_qs(parsed.query)
            if "schema" in qs and qs["schema"]:
                schema = qs["schema"][0]
        return "postgres", (base_url, schema)
    return "sqlite", cfg.get("path", "bot_data.db")


class Database:
    def __init__(self, path_or_config: Union[str, dict] = "bot_data.db"):
        self.backend, self.connection_arg = _normalize_config(path_or_config)
        self.connection = None
        self._connect()
        self._create_tables()

    def _connect(self):
        if self.backend == "sqlite":
            self.connection = sqlite3.connect(self.connection_arg, check_same_thread=False)
            self.connection.row_factory = sqlite3.Row
        else:
            url, schema = self.connection_arg
            self.connection = psycopg2.connect(url)
            if schema:
                with self.connection.cursor() as cur:
                    cur.execute("SET search_path TO %s", (schema,))
            # Use RealDictCursor so rows behave like dicts (same as SQLite Row)
            self._cursor_factory = pg_extras.RealDictCursor

    def _cursor(self):
        if self.backend == "sqlite":
            return self.connection.cursor()
        return self.connection.cursor(cursor_factory=self._cursor_factory)

    def _ph(self, n: int) -> str:
        """Placeholder string for parameterized queries."""
        if self.backend == "sqlite":
            return ",".join("?" * n)
        return ",".join("%s" for _ in range(n))

    def _create_tables(self):
        c = self._cursor()
        if self.backend == "sqlite":
            c.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    channel_id INTEGER NOT NULL,
                    text TEXT NOT NULL,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    summarized_minute BOOLEAN DEFAULT 0,
                    summarized_hourly BOOLEAN DEFAULT 0,
                    summarized_daily BOOLEAN DEFAULT 0,
                    countries TEXT,
                    regions TEXT,
                    keywords_found TEXT,
                    bot_name TEXT,
                    original_text TEXT,
                    replaced_text TEXT
                )
            """)
            c.execute("""
                CREATE TABLE IF NOT EXISTS summaries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    summary_text TEXT NOT NULL,
                    message_count INTEGER NOT NULL,
                    summary_type TEXT NOT NULL,
                    target_entity TEXT NOT NULL,
                    bot_name TEXT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            # SQLite: ensure columns exist (migrations)
            c.execute("PRAGMA table_info(messages)")
            cols = [r[1] for r in c.fetchall()]
            for col, typ in [("bot_name", "TEXT"), ("original_text", "TEXT"), ("replaced_text", "TEXT"), ("summarized_minute", "BOOLEAN DEFAULT 0")]:
                if col not in cols:
                    c.execute(f"ALTER TABLE messages ADD COLUMN {col} {typ}")
            c.execute("PRAGMA table_info(summaries)")
            cols2 = [r[1] for r in c.fetchall()]
            if "bot_name" not in cols2:
                c.execute("ALTER TABLE summaries ADD COLUMN bot_name TEXT")
        else:
            # PostgreSQL
            c.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id SERIAL PRIMARY KEY,
                    channel_id BIGINT NOT NULL,
                    text TEXT NOT NULL,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    summarized_minute BOOLEAN DEFAULT FALSE,
                    summarized_hourly BOOLEAN DEFAULT FALSE,
                    summarized_daily BOOLEAN DEFAULT FALSE,
                    countries TEXT,
                    regions TEXT,
                    keywords_found TEXT,
                    bot_name TEXT,
                    original_text TEXT,
                    replaced_text TEXT
                )
            """)
            c.execute("""
                CREATE TABLE IF NOT EXISTS summaries (
                    id SERIAL PRIMARY KEY,
                    summary_text TEXT NOT NULL,
                    message_count INTEGER NOT NULL,
                    summary_type TEXT NOT NULL,
                    target_entity TEXT NOT NULL,
                    bot_name TEXT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            # PostgreSQL: add columns if missing
            for table, column in [
                ("messages", "bot_name"), ("messages", "original_text"), ("messages", "replaced_text"), ("messages", "summarized_minute"),
                ("summaries", "bot_name")
            ]:
                c.execute(
                    "SELECT 1 FROM information_schema.columns WHERE table_name = %s AND column_name = %s",
                    (table, column)
                )
                if c.fetchone() is None:
                    if column == "summarized_minute":
                        c.execute("ALTER TABLE messages ADD COLUMN summarized_minute BOOLEAN DEFAULT FALSE")
                    else:
                        c.execute(f"ALTER TABLE {table} ADD COLUMN {column} TEXT")
        self.connection.commit()

    def _row_to_dict(self, row) -> dict:
        return dict(row)

    def _first_value(self, cursor) -> Any:
        """Return the first column of the first row (for COUNT etc.)."""
        row = cursor.fetchone()
        if row is None:
            return None
        # sqlite3.Row: row[0]; RealDictCursor: row is dict, take first value
        try:
            return row[0]
        except (TypeError, KeyError):
            return next(iter(row.values()))

    def add_message(self, channel_id, text, countries=None, regions=None, keywords=None, bot_name=None, original_text=None, replaced_text=None):
        countries_str = ",".join(countries) if countries else None
        regions_str = ",".join(regions) if regions else None
        keywords_str = ",".join(keywords) if keywords else None
        c = self._cursor()
        if self.backend == "sqlite":
            c.execute(
                "INSERT INTO messages (channel_id, text, countries, regions, keywords_found, bot_name, original_text, replaced_text) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (channel_id, text, countries_str, regions_str, keywords_str, bot_name, original_text, replaced_text)
            )
            self.connection.commit()
            return c.lastrowid
        else:
            c.execute(
                """INSERT INTO messages (channel_id, text, countries, regions, keywords_found, bot_name, original_text, replaced_text)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
                (channel_id, text, countries_str, regions_str, keywords_str, bot_name, original_text, replaced_text)
            )
            row = c.fetchone()
            self.connection.commit()
            return row["id"] if row else None

    def get_messages_for_schedule(self, schedule_type: str, bot_name: str = None):
        if schedule_type == "minute":
            column = "summarized_minute"
        elif schedule_type == "hourly":
            column = "summarized_hourly"
        else:
            column = "summarized_daily"
        c = self._cursor()
        # PostgreSQL: boolean column must compare to FALSE/TRUE, not 0/1
        unsummarized = "FALSE" if self.backend == "postgres" else "0"
        ph = self._ph(1)
        if bot_name:
            c.execute(f"SELECT * FROM messages WHERE {column} = {unsummarized} AND bot_name = {ph}", (bot_name,))
        else:
            c.execute(f"SELECT * FROM messages WHERE {column} = {unsummarized}")
        return [self._row_to_dict(row) for row in c.fetchall()]

    def mark_as_summarized(self, message_ids: List[int], schedule_type: str):
        if not message_ids:
            return
        if schedule_type == "minute":
            column = "summarized_minute"
        elif schedule_type == "hourly":
            column = "summarized_hourly"
        else:
            column = "summarized_daily"
        ph = self._ph(len(message_ids))
        c = self._cursor()
        # PostgreSQL: boolean column must use TRUE, not 1
        value = "TRUE" if self.backend == "postgres" else "1"
        c.execute(f"UPDATE messages SET {column} = {value} WHERE id IN ({ph})", message_ids)
        self.connection.commit()

    def save_summary(self, summary_text: str, message_count: int,
                     summary_type: str, target_entity: str, bot_name: str = None) -> int:
        c = self._cursor()
        if self.backend == "sqlite":
            c.execute(
                """INSERT INTO summaries (summary_text, message_count, summary_type, target_entity, bot_name) VALUES (?, ?, ?, ?, ?)""",
                (summary_text, message_count, summary_type, target_entity, bot_name)
            )
            self.connection.commit()
            return c.lastrowid
        else:
            c.execute(
                """INSERT INTO summaries (summary_text, message_count, summary_type, target_entity, bot_name)
                   VALUES (%s, %s, %s, %s, %s) RETURNING id""",
                (summary_text, message_count, summary_type, target_entity, bot_name)
            )
            row = c.fetchone()
            self.connection.commit()
            return row["id"] if row else None

    def get_recent_messages(self, limit: int = 100, offset: int = 0) -> List[dict]:
        c = self._cursor()
        if self.backend == "postgres":
            c.execute(
                "SELECT id, channel_id, text, timestamp, countries, regions, keywords_found, bot_name, "
                "summarized_minute, summarized_hourly, summarized_daily FROM messages ORDER BY id DESC LIMIT %s OFFSET %s",
                (limit, offset)
            )
        else:
            c.execute(
                "SELECT id, channel_id, text, timestamp, countries, regions, keywords_found, bot_name, "
                "summarized_minute, summarized_hourly, summarized_daily FROM messages ORDER BY id DESC LIMIT ? OFFSET ?",
                (limit, offset)
            )
        return [self._row_to_dict(row) for row in c.fetchall()]

    def get_recent_summaries(self, limit: int = 100, offset: int = 0) -> List[dict]:
        c = self._cursor()
        if self.backend == "postgres":
            c.execute(
                "SELECT id, summary_text, message_count, summary_type, target_entity, bot_name, timestamp "
                "FROM summaries ORDER BY id DESC LIMIT %s OFFSET %s",
                (limit, offset)
            )
        else:
            c.execute(
                "SELECT id, summary_text, message_count, summary_type, target_entity, bot_name, timestamp "
                "FROM summaries ORDER BY id DESC LIMIT ? OFFSET ?",
                (limit, offset)
            )
        return [self._row_to_dict(row) for row in c.fetchall()]

    def get_counts(self) -> dict:
        c = self._cursor()
        c.execute("SELECT COUNT(*) FROM messages")
        messages_count = self._first_value(c)
        c.execute("SELECT COUNT(*) FROM summaries")
        summaries_count = self._first_value(c)
        return {"messages": messages_count, "summaries": summaries_count}

    def close(self):
        if self.connection:
            self.connection.close()

    def get_stats(self):
        c = self._cursor()
        c.execute("SELECT COUNT(*) FROM messages")
        total = self._first_value(c)
        daily_done = "TRUE" if self.backend == "postgres" else "1"
        c.execute(f"SELECT COUNT(*) FROM messages WHERE summarized_daily = {daily_done}")
        summarized = self._first_value(c)
        return {"total_messages": total, "summarized_messages": summarized}
