"""SQLite-backed database manager.
Provides async-friendly CRUD operations for users, conversations, messages, and agent sessions.
"""
import asyncio
import os
from typing import Optional, Dict, Any, List, Tuple
import sqlite3
import uuid
import json
import logging
from app.config import settings

logger = logging.getLogger(__name__)


def _dict_factory(cursor, row) -> Dict[str, Any]:
    return {col[0]: row[idx] for idx, col in enumerate(cursor.description)}


class DatabaseManager:
    """Manages SQLite connections and operations."""

    def __init__(self):
        self.db_path: str = settings.SQLITE_DB_PATH
        self._conn: Optional[sqlite3.Connection] = None
        self._connect_and_init()

    def _connect_and_init(self):
        os.makedirs(os.path.dirname(self.db_path) or ".", exist_ok=True)
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = _dict_factory
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.execute("PRAGMA journal_mode = WAL")
        self._conn.execute("PRAGMA synchronous = NORMAL")
        cur = self._conn.cursor()
        # Create minimal schema if not exists
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT UNIQUE,
                name TEXT,
                password_hash TEXT,
                preferences TEXT
            );
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                user_id TEXT,
                title TEXT,
                context TEXT,
                created_at INTEGER DEFAULT (strftime('%s','now')),
                updated_at INTEGER DEFAULT (strftime('%s','now'))
            );
            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY,
                conversation_id TEXT,
                role TEXT,
                sender TEXT,
                agent_type TEXT,
                content TEXT,
                metadata TEXT,
                created_at INTEGER DEFAULT (strftime('%s','now'))
            );
            CREATE TABLE IF NOT EXISTS agent_sessions (
                id TEXT PRIMARY KEY,
                user_id TEXT,
                agent_name TEXT,
                expires_at INTEGER
            );
            """
        )
        self._ensure_schema()
        cur.executescript(
            """
            CREATE INDEX IF NOT EXISTS idx_conversations_user_updated ON conversations(user_id, updated_at DESC);
            CREATE INDEX IF NOT EXISTS idx_messages_conversation_created ON messages(conversation_id, created_at ASC);
            """
        )
        self._conn.commit()
        logger.info(f"SQLite database initialized at {self.db_path}")

    def _ensure_schema(self):
        """Ensure new columns exist for backward compatibility with existing databases."""
        cur = self._conn.cursor()

        def column_exists(table: str, column: str) -> bool:
            cur.execute(f"PRAGMA table_info({table})")
            return any(row["name"] == column for row in cur.fetchall())

        def add_column(table: str, definition: str):
            column = definition.split()[0]
            if not column_exists(table, column):
                cur.execute(f"ALTER TABLE {table} ADD COLUMN {definition}")

        add_column("messages", "sender TEXT")
        add_column("messages", "agent_type TEXT")
        add_column("messages", "metadata TEXT")
        add_column("conversations", "created_at INTEGER DEFAULT (strftime('%s','now'))")
        add_column("conversations", "updated_at INTEGER DEFAULT (strftime('%s','now'))")
        self._conn.commit()

    async def _execute(self, query: str, params: Tuple = ()) -> sqlite3.Cursor:
        def _run():
            cur = self._conn.cursor()
            cur.execute(query, params)
            self._conn.commit()
            return cur
        return await asyncio.to_thread(_run)

    async def _query_all(self, query: str, params: Tuple = ()) -> List[Dict[str, Any]]:
        cur = await self._execute(query, params)
        return cur.fetchall() or []

    async def _query_one(self, query: str, params: Tuple = ()) -> Optional[Dict[str, Any]]:
        cur = await self._execute(query, params)
        row = cur.fetchone()
        return row if row else None

    # Users
    async def create_user(self, user_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        user_id = user_data.get("id") or str(uuid.uuid4())
        email = user_data.get("email")
        name = user_data.get("name")
        password_hash = user_data.get("password_hash")
        prefs = json.dumps(user_data.get("preferences") or {})
        await self._execute(
            "INSERT OR REPLACE INTO users (id, email, name, password_hash, preferences) VALUES (?,?,?,?,?)",
            (user_id, email, name, password_hash, prefs),
        )
        return {"id": user_id, "email": email, "name": name, "password_hash": password_hash, "preferences": json.loads(prefs)}

    async def get_user(self, user_id: str) -> Optional[Dict[str, Any]]:
        row = await self._query_one("SELECT * FROM users WHERE id=?", (user_id,))
        if row and row.get("preferences"):
            try:
                row["preferences"] = json.loads(row["preferences"]) or {}
            except Exception:
                row["preferences"] = {}
        return row

    async def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        row = await self._query_one("SELECT * FROM users WHERE email=?", (email,))
        if row and row.get("preferences"):
            try:
                row["preferences"] = json.loads(row["preferences"]) or {}
            except Exception:
                row["preferences"] = {}
        return row

    async def update_user_preferences(self, user_id: str, preferences: Dict[str, Any]) -> bool:
        prefs = json.dumps(preferences or {})
        await self._execute("UPDATE users SET preferences=? WHERE id=?", (prefs, user_id))
        return True

    # Conversations
    async def create_conversation(self, conversation_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        conv_id = conversation_data.get("id") or str(uuid.uuid4())
        user_id = conversation_data.get("user_id")
        title = conversation_data.get("title") or "Conversation"
        context = json.dumps(conversation_data.get("context") or {})
        await self._execute(
            "INSERT INTO conversations (id, user_id, title, context) VALUES (?,?,?,?)",
            (conv_id, user_id, title, context),
        )
        return {
            "id": conv_id,
            "user_id": user_id,
            "title": title,
            "context": json.loads(context),
        }

    async def get_conversation(self, conversation_id: str) -> Optional[Dict[str, Any]]:
        row = await self._query_one("SELECT * FROM conversations WHERE id=?", (conversation_id,))
        if row and row.get("context"):
            try:
                row["context"] = json.loads(row["context"]) or {}
            except Exception:
                row["context"] = {}
        return row

    async def get_user_conversations(self, user_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        rows = await self._query_all(
            "SELECT * FROM conversations WHERE user_id=? ORDER BY updated_at DESC LIMIT ?",
            (user_id, limit),
        )
        for r in rows:
            try:
                r["context"] = json.loads(r.get("context") or "{}")
            except Exception:
                r["context"] = {}
        return rows

    async def update_conversation_context(self, conversation_id: str, context: Dict[str, Any]) -> bool:
        ctx = json.dumps(context or {})
        await self._execute(
            "UPDATE conversations SET context=?, updated_at=strftime('%s','now') WHERE id=?",
            (ctx, conversation_id),
        )
        return True

    async def delete_conversation(self, conversation_id: str) -> bool:
        await self._execute("DELETE FROM messages WHERE conversation_id=?", (conversation_id,))
        await self._execute("DELETE FROM conversations WHERE id=?", (conversation_id,))
        return True

    # Messages
    async def add_message(self, message_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        msg_id = message_data.get("id") or str(uuid.uuid4())
        conversation_id = message_data.get("conversation_id")
        role = message_data.get("role")
        content = message_data.get("content")
        sender = message_data.get("sender") or role
        agent_type = message_data.get("agent_type")
        metadata = message_data.get("metadata") or {}
        metadata_json = json.dumps(metadata)
        await self._execute(
            "INSERT INTO messages (id, conversation_id, role, sender, agent_type, content, metadata) VALUES (?,?,?,?,?,?,?)",
            (msg_id, conversation_id, role, sender, agent_type, content, metadata_json),
        )
        return {
            "id": msg_id,
            "conversation_id": conversation_id,
            "role": role,
            "sender": sender,
            "agent_type": agent_type,
            "content": content,
            "metadata": metadata,
        }

    async def get_conversation_messages(self, conversation_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        rows = await self._query_all(
            "SELECT * FROM messages WHERE conversation_id=? ORDER BY created_at ASC LIMIT ?",
            (conversation_id, limit),
        )
        for row in rows:
            if row.get("metadata"):
                try:
                    row["metadata"] = json.loads(row["metadata"])
                except Exception:
                    row["metadata"] = {}
            else:
                row["metadata"] = {}
        return rows

    # Agent sessions
    async def create_agent_session(self, session_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        sess_id = session_data.get("id") or str(uuid.uuid4())
        user_id = session_data.get("user_id")
        agent_name = session_data.get("agent_name")
        expires_at = session_data.get("expires_at")  # epoch seconds
        await self._execute(
            "INSERT INTO agent_sessions (id, user_id, agent_name, expires_at) VALUES (?,?,?,?)",
            (sess_id, user_id, agent_name, expires_at),
        )
        return {"id": sess_id, **session_data}

    async def get_agent_session(self, user_id: str, agent_name: str) -> Optional[Dict[str, Any]]:
        row = await self._query_one(
            "SELECT * FROM agent_sessions WHERE user_id=? AND agent_name=? AND (expires_at IS NULL OR expires_at > strftime('%s','now')) ORDER BY expires_at DESC LIMIT 1",
            (user_id, agent_name),
        )
        return row

    async def update_agent_session(self, session_id: str, session_data: Dict[str, Any]) -> bool:
        fields = []
        params: List[Any] = []
        for k in ("user_id", "agent_name", "expires_at"):
            if k in session_data:
                fields.append(f"{k}=?")
                params.append(session_data[k])
        if not fields:
            return True
        params.append(session_id)
        await self._execute(f"UPDATE agent_sessions SET {', '.join(fields)} WHERE id=?", tuple(params))
        return True


# Global database manager instance
db_manager = DatabaseManager()