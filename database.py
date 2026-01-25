"""
Database operations for storing messages and tracking summaries.
"""

import sqlite3
from datetime import datetime
from typing import List, Optional
import logging

logger = logging.getLogger(__name__)


class Database:
    """SQLite database handler for bot messages."""
    
    def __init__(self, db_path: str = "bot_data.db"):
        """
        Initialize database connection.
        
        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path
        self.connection = None
        self._connect()
        self._create_tables()
        logger.info(f"Database initialized at: {db_path}")
    
    def _connect(self):
        """Establish database connection."""
        self.connection = sqlite3.connect(self.db_path, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
    
    def _create_tables(self):
        """Create necessary tables if they don't exist."""
        cursor = self.connection.cursor()
        
        # Table for storing messages
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                channel_id INTEGER NOT NULL,
                text TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                summarized BOOLEAN DEFAULT 0
            )
        """)
        
        # Table for tracking summaries
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS summaries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                summary_text TEXT NOT NULL,
                message_count INTEGER NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        self.connection.commit()
        logger.debug("Database tables created/verified")
    
    def add_message(self, channel_id: int, text: str) -> int:
        """
        Add a new message to the database.
        
        Args:
            channel_id: ID of the channel
            text: Message text
        
        Returns:
            ID of inserted message
        """
        cursor = self.connection.cursor()
        cursor.execute(
            "INSERT INTO messages (channel_id, text) VALUES (?, ?)",
            (channel_id, text)
        )
        self.connection.commit()
        message_id = cursor.lastrowid
        logger.debug(f"Message added to DB with ID: {message_id}")
        return message_id
    
    def get_unsummarized_messages(self) -> List[dict]:
        """
        Get all messages that haven't been summarized yet.
        
        Returns:
            List of message dictionaries
        """
        cursor = self.connection.cursor()
        cursor.execute(
            "SELECT id, channel_id, text, timestamp FROM messages WHERE summarized = 0 ORDER BY timestamp"
        )
        messages = [dict(row) for row in cursor.fetchall()]
        logger.debug(f"Retrieved {len(messages)} unsummarized messages")
        return messages
    
    def mark_messages_as_summarized(self, message_ids: List[int]):
        """
        Mark messages as summarized.
        
        Args:
            message_ids: List of message IDs to mark
        """
        if not message_ids:
            return
        
        cursor = self.connection.cursor()
        placeholders = ",".join("?" * len(message_ids))
        cursor.execute(
            f"UPDATE messages SET summarized = 1 WHERE id IN ({placeholders})",
            message_ids
        )
        self.connection.commit()
        logger.info(f"Marked {len(message_ids)} messages as summarized")
    
    def save_summary(self, summary_text: str, message_count: int) -> int:
        """
        Save a generated summary.
        
        Args:
            summary_text: The summary text
            message_count: Number of messages summarized
        
        Returns:
            ID of inserted summary
        """
        cursor = self.connection.cursor()
        cursor.execute(
            "INSERT INTO summaries (summary_text, message_count) VALUES (?, ?)",
            (summary_text, message_count)
        )
        self.connection.commit()
        summary_id = cursor.lastrowid
        logger.info(f"Summary saved to DB with ID: {summary_id}")
        return summary_id
    
    def close(self):
        """Close database connection."""
        if self.connection:
            self.connection.close()
            logger.info("Database connection closed")
