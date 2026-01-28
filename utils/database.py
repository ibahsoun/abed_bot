"""
Database operations for storing messages and tracking summaries.
"""

import sqlite3
import logging
from typing import List

logger = logging.getLogger(__name__)

class Database:
    def __init__(self, db_path: str = "bot_data.db"):
        self.db_path = db_path
        self.connection = None
        self._connect()
        self._create_tables()

    def _connect(self):
        self.connection = sqlite3.connect(self.db_path, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row

    def _create_tables(self):
        cursor = self.connection.cursor()
        # Main messages table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                channel_id INTEGER NOT NULL,
                text TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                summarized_hourly BOOLEAN DEFAULT 0,
                summarized_daily BOOLEAN DEFAULT 0,
                countries TEXT,
                regions TEXT,
                keywords_found TEXT
            )
        """)
        # Tracking generated summaries
        cursor.execute("""
                    CREATE TABLE IF NOT EXISTS summaries (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        summary_text TEXT NOT NULL,
                        message_count INTEGER NOT NULL,
                        summary_type TEXT NOT NULL,    -- 'hourly' or 'daily'
                        target_entity TEXT NOT NULL,   -- 'lebanon', 'gulf', etc.
                        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                    )
                """)
        self.connection.commit()

    def add_message(self, channel_id, text, countries=None, regions=None, keywords=None):
        countries_str = ",".join(countries) if countries else None
        regions_str = ",".join(regions) if regions else None
        keywords_str = ",".join(keywords) if keywords else None
        cursor = self.connection.cursor()
        cursor.execute(
            "INSERT INTO messages (channel_id, text, countries, regions, keywords_found) VALUES (?, ?, ?, ?, ?)",
            (channel_id, text, countries_str, regions_str, keywords_str)
        )
        self.connection.commit()
        return cursor.lastrowid

    def get_messages_for_schedule(self, schedule_type: str):
        column = "summarized_hourly" if schedule_type == "hourly" else "summarized_daily"
        cursor = self.connection.cursor()
        cursor.execute(f"SELECT * FROM messages WHERE {column} = 0")
        return [dict(row) for row in cursor.fetchall()]

    def mark_as_summarized(self, message_ids: List[int], schedule_type: str):
        if not message_ids: return
        column = "summarized_hourly" if schedule_type == "hourly" else "summarized_daily"
        placeholders = ",".join("?" * len(message_ids))
        self.connection.cursor().execute(
            f"UPDATE messages SET {column} = 1 WHERE id IN ({placeholders})",
            message_ids
        )
        self.connection.commit()

    def save_summary(self, summary_text: str, message_count: int, 
                        summary_type: str, target_entity: str) -> int:
            """
            Saves the summary with its type and category/entity name.
            """
            cursor = self.connection.cursor()
            cursor.execute(
                """INSERT INTO summaries 
                (summary_text, message_count, summary_type, target_entity) 
                VALUES (?, ?, ?, ?)""",
                (summary_text, message_count, summary_type, target_entity)
            )
            self.connection.commit()
            return cursor.lastrowid

    def close(self):
        if self.connection: self.connection.close()
        