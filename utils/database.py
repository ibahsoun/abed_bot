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
        # Tracking generated summaries
        cursor.execute("""
                    CREATE TABLE IF NOT EXISTS summaries (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        summary_text TEXT NOT NULL,
                        message_count INTEGER NOT NULL,
                        summary_type TEXT NOT NULL,    -- 'hourly' or 'daily'
                        target_entity TEXT NOT NULL,   -- 'lebanon', 'gulf', etc.
                        bot_name TEXT,
                        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                    )
                """)
        # Ensure columns exist for older DBs (safe migrations)
        cursor.execute("PRAGMA table_info(messages)")
        cols = [r[1] for r in cursor.fetchall()]
        if 'bot_name' not in cols:
            cursor.execute('ALTER TABLE messages ADD COLUMN bot_name TEXT')
        if 'original_text' not in cols:
            cursor.execute('ALTER TABLE messages ADD COLUMN original_text TEXT')
        if 'replaced_text' not in cols:
            cursor.execute('ALTER TABLE messages ADD COLUMN replaced_text TEXT')
        if 'summarized_minute' not in cols:
            cursor.execute('ALTER TABLE messages ADD COLUMN summarized_minute BOOLEAN DEFAULT 0')
        cursor.execute("PRAGMA table_info(summaries)")
        cols2 = [r[1] for r in cursor.fetchall()]
        if 'bot_name' not in cols2:
            cursor.execute('ALTER TABLE summaries ADD COLUMN bot_name TEXT')
        self.connection.commit()

    def add_message(self, channel_id, text, countries=None, regions=None, keywords=None, bot_name=None, original_text=None, replaced_text=None):
        countries_str = ",".join(countries) if countries else None
        regions_str = ",".join(regions) if regions else None
        keywords_str = ",".join(keywords) if keywords else None
        cursor = self.connection.cursor()
        cursor.execute(
            "INSERT INTO messages (channel_id, text, countries, regions, keywords_found, bot_name, original_text, replaced_text) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (channel_id, text, countries_str, regions_str, keywords_str, bot_name, original_text, replaced_text)
        )
        self.connection.commit()
        return cursor.lastrowid

    def get_messages_for_schedule(self, schedule_type: str, bot_name: str = None):
        if schedule_type == "minute":
            column = "summarized_minute"
        elif schedule_type == "hourly":
            column = "summarized_hourly"
        else:  # daily or other
            column = "summarized_daily"
        
        cursor = self.connection.cursor()
        if bot_name:
            cursor.execute(f"SELECT * FROM messages WHERE {column} = 0 AND bot_name = ?", (bot_name,))
        else:
            cursor.execute(f"SELECT * FROM messages WHERE {column} = 0")
        return [dict(row) for row in cursor.fetchall()]

    def mark_as_summarized(self, message_ids: List[int], schedule_type: str):
        if not message_ids: return
        if schedule_type == "minute":
            column = "summarized_minute"
        elif schedule_type == "hourly":
            column = "summarized_hourly"
        else:  # daily or other
            column = "summarized_daily"
        
        placeholders = ",".join("?" * len(message_ids))
        self.connection.cursor().execute(
            f"UPDATE messages SET {column} = 1 WHERE id IN ({placeholders})",
            message_ids
        )
        self.connection.commit()

    def save_summary(self, summary_text: str, message_count: int, 
                         summary_type: str, target_entity: str, bot_name: str = None) -> int:
             """
             Saves the summary with its type and category/entity name.
             """
             cursor = self.connection.cursor()
             cursor.execute(
                 """INSERT INTO summaries 
                 (summary_text, message_count, summary_type, target_entity, bot_name) 
                 VALUES (?, ?, ?, ?, ?)""",
                 (summary_text, message_count, summary_type, target_entity, bot_name))
             self.connection.commit()
             return cursor.lastrowid

    def close(self):
        if self.connection: self.connection.close()
        
    def get_stats(self):
        cursor = self.conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM messages")
        total = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM messages WHERE summarized=1")
        summarized = cursor.fetchone()[0]

        return {
            "total_messages": total,
            "summarized_messages": summarized
        }
