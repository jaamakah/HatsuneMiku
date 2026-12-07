from __future__ import annotations
import sqlite3
import uuid
import os
import hashlib
import hmac
from contextlib import contextmanager
from typing import Any
from pathlib import Path

class Database:
    def __init__(self, path: Path):
        self.path = str(path)
        self._init_db()

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_db(self):
        with self._connect() as c:
            c.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS settings (
              key TEXT PRIMARY KEY, value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS local_account (
              id INTEGER PRIMARY KEY CHECK (id = 1),
              username TEXT NOT NULL COLLATE NOCASE UNIQUE,
              password_salt BLOB NOT NULL,
              password_hash BLOB NOT NULL,
              created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS tasks (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              title TEXT NOT NULL, done INTEGER NOT NULL DEFAULT 0,
              created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS clipboard_items (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              text TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS chat_sessions (
              id TEXT PRIMARY KEY, title TEXT NOT NULL DEFAULT 'New chat',
              created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
              updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS conversations (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              role TEXT NOT NULL, content TEXT NOT NULL,
              created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
              session_id TEXT
            );
            CREATE TABLE IF NOT EXISTS clipboard_images (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              path TEXT NOT NULL, label TEXT NOT NULL DEFAULT 'Clipboard image',
              created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_clipboard_created ON clipboard_items(created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_conversations_created ON conversations(created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_clipboard_images_created ON clipboard_images(created_at DESC);
            """)
            columns = {row[1] for row in c.execute("PRAGMA table_info(conversations)").fetchall()}
            if "session_id" not in columns:
                c.execute("ALTER TABLE conversations ADD COLUMN session_id TEXT")
            c.execute("CREATE INDEX IF NOT EXISTS idx_conversations_session ON conversations(session_id, id)")
            legacy = c.execute("SELECT COUNT(*) AS n FROM conversations WHERE session_id IS NULL").fetchone()["n"]
            if legacy:
                legacy_id = "legacy-history"
                c.execute("INSERT OR IGNORE INTO chat_sessions(id,title) VALUES(?,?)", (legacy_id, "Previous conversation"))
                c.execute("UPDATE conversations SET session_id=? WHERE session_id IS NULL", (legacy_id,))


    def local_account_exists(self) -> bool:
        with self._connect() as c:
            return c.execute("SELECT 1 FROM local_account WHERE id=1").fetchone() is not None

    def local_account_username(self) -> str:
        with self._connect() as c:
            row = c.execute("SELECT username FROM local_account WHERE id=1").fetchone()
            return str(row["username"]) if row else ""

    def create_local_account(self, username: str, password: str) -> bool:
        username = " ".join(str(username or "").split())
        if len(username) < 3 or len(username) > 32 or not username.replace("_", "").replace("-", "").isalnum():
            raise ValueError("Username must be 3–32 characters and use letters, numbers, _ or -.")
        if len(password or "") < 8:
            raise ValueError("Password must contain at least 8 characters.")
        salt = os.urandom(16)
        digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32)
        with self._connect() as c:
            if c.execute("SELECT 1 FROM local_account WHERE id=1").fetchone():
                raise ValueError("A local account already exists on this device.")
            c.execute("INSERT INTO local_account(id,username,password_salt,password_hash) VALUES(1,?,?,?)", (username, salt, digest))
        return True

    def reset_local_account_password(self, new_password: str) -> None:
        """Reset the single local account password for a user with access to this device database."""
        if len(new_password or "") < 8:
            raise ValueError("Password must contain at least 8 characters.")
        salt = os.urandom(16)
        digest = hashlib.scrypt(new_password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32)
        with self._connect() as c:
            if not c.execute("SELECT 1 FROM local_account WHERE id=1").fetchone():
                raise ValueError("No local account exists on this device.")
            c.execute("UPDATE local_account SET password_salt=?, password_hash=? WHERE id=1", (salt, digest))

    def verify_local_account(self, username: str, password: str) -> bool:
        with self._connect() as c:
            row = c.execute("SELECT username,password_salt,password_hash FROM local_account WHERE id=1").fetchone()
        if not row or not hmac.compare_digest(str(row["username"]).casefold(), str(username or "").strip().casefold()):
            return False
        candidate = hashlib.scrypt(str(password or "").encode("utf-8"), salt=bytes(row["password_salt"]), n=2**14, r=8, p=1, dklen=32)
        return hmac.compare_digest(candidate, bytes(row["password_hash"]))

    def create_chat_session(self, title: str = "New chat") -> str:
        session_id = uuid.uuid4().hex
        with self._connect() as c:
            c.execute("INSERT INTO chat_sessions(id,title) VALUES(?,?)", (session_id, (title or "New chat")[:80]))
        return session_id

    def list_chat_sessions(self, limit: int = 40):
        with self._connect() as c:
            rows = c.execute("""SELECT s.id, s.title, s.created_at, s.updated_at,
                (SELECT content FROM conversations m WHERE m.session_id=s.id AND m.role='user' ORDER BY m.id ASC LIMIT 1) AS first_message
                FROM chat_sessions s ORDER BY s.updated_at DESC LIMIT ?""", (limit,)).fetchall()
            return [dict(r) for r in rows]

    def get_or_create_chat_session(self) -> str:
        rows = self.list_chat_sessions(1)
        return rows[0]["id"] if rows else self.create_chat_session()

    def get_setting(self, key: str, default: str = "") -> str:
        with self._connect() as c:
            row = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
            return str(row["value"]) if row else default

    def set_setting(self, key: str, value: Any) -> None:
        with self._connect() as c:
            c.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                      (key, str(value)))

    def add_task(self, title: str) -> int:
        with self._connect() as c:
            cur = c.execute("INSERT INTO tasks(title) VALUES(?)", (title.strip(),))
            return int(cur.lastrowid)

    def list_tasks(self):
        with self._connect() as c:
            return [dict(r) for r in c.execute("SELECT id,title,done,created_at FROM tasks ORDER BY done, id DESC")]

    def set_task_done(self, task_id: int, done: bool):
        with self._connect() as c:
            c.execute("UPDATE tasks SET done=? WHERE id=?", (int(done), task_id))

    def delete_task(self, task_id: int):
        with self._connect() as c:
            c.execute("DELETE FROM tasks WHERE id=?", (task_id,))

    def add_clipboard(self, text: str, limit: int = 200):
        text = (text or "").strip()
        if not text or len(text) > 20000:
            return
        with self._connect() as c:
            exists = c.execute("SELECT id FROM clipboard_items WHERE text=? ORDER BY id DESC LIMIT 1", (text,)).fetchone()
            if exists:
                c.execute("DELETE FROM clipboard_items WHERE id=?", (exists["id"],))
            c.execute("INSERT INTO clipboard_items(text) VALUES(?)", (text,))
            c.execute("DELETE FROM clipboard_items WHERE id NOT IN (SELECT id FROM clipboard_items ORDER BY id DESC LIMIT ?)", (limit,))

    def list_clipboard(self, query: str = "", limit: int = 100):
        with self._connect() as c:
            if query.strip():
                q = f"%{query.strip()}%"
                rows = c.execute("SELECT id,text,created_at FROM clipboard_items WHERE text LIKE ? ORDER BY id DESC LIMIT ?", (q, limit))
            else:
                rows = c.execute("SELECT id,text,created_at FROM clipboard_items ORDER BY id DESC LIMIT ?", (limit,))
            return [dict(r) for r in rows]

    def clear_clipboard(self):
        with self._connect() as c:
            c.execute("DELETE FROM clipboard_items")


    def add_clipboard_image(self, path: str, label: str = "Clipboard image", limit: int = 100):
        path = str(path or "").strip()
        if not path:
            return
        with self._connect() as c:
            c.execute("INSERT INTO clipboard_images(path,label) VALUES(?,?)", (path, (label or "Clipboard image")[:180]))
            c.execute("DELETE FROM clipboard_images WHERE id NOT IN (SELECT id FROM clipboard_images ORDER BY id DESC LIMIT ?)", (limit,))

    def list_clipboard_images(self, limit: int = 100):
        with self._connect() as c:
            rows = c.execute("SELECT id,path,label,created_at FROM clipboard_images ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            return [dict(r) for r in rows]

    def clear_clipboard_images(self):
        with self._connect() as c:
            c.execute("DELETE FROM clipboard_images")

    def save_conversation(self, role: str, content: str, limit: int = 500, session_id: str | None = None):
        session_id = session_id or self.get_or_create_chat_session()
        with self._connect() as c:
            c.execute("INSERT OR IGNORE INTO chat_sessions(id,title) VALUES(?,?)", (session_id, "New chat"))
            c.execute("INSERT INTO conversations(role,content,session_id) VALUES(?,?,?)", (role, content, session_id))
            if role == "user":
                row = c.execute("SELECT title FROM chat_sessions WHERE id=?", (session_id,)).fetchone()
                if row and row["title"] == "New chat":
                    title = " ".join((content or "").split())[:58] or "New chat"
                    c.execute("UPDATE chat_sessions SET title=?, updated_at=CURRENT_TIMESTAMP WHERE id=?", (title, session_id))
                else:
                    c.execute("UPDATE chat_sessions SET updated_at=CURRENT_TIMESTAMP WHERE id=?", (session_id,))
            else:
                c.execute("UPDATE chat_sessions SET updated_at=CURRENT_TIMESTAMP WHERE id=?", (session_id,))
            c.execute("DELETE FROM conversations WHERE id NOT IN (SELECT id FROM conversations ORDER BY id DESC LIMIT ?)", (limit,))

    def load_conversation(self, limit: int = 30, session_id: str | None = None):
        with self._connect() as c:
            if session_id:
                rows = c.execute("SELECT role,content FROM conversations WHERE session_id=? ORDER BY id DESC LIMIT ?", (session_id, limit)).fetchall()
            else:
                rows = c.execute("SELECT role,content FROM conversations ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]

    def rename_chat_session(self, session_id: str, title: str) -> bool:
        session_id = str(session_id or "").strip()
        title = " ".join(str(title or "").split())[:80]
        if not session_id or not title:
            return False
        with self._connect() as c:
            cur = c.execute(
                "UPDATE chat_sessions SET title=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (title, session_id),
            )
            return cur.rowcount > 0

    def delete_chat_session(self, session_id: str) -> bool:
        """Delete one chat and all of its messages atomically."""
        session_id = str(session_id or "").strip()
        if not session_id:
            return False
        with self._connect() as c:
            exists = c.execute(
                "SELECT 1 FROM chat_sessions WHERE id=?",
                (session_id,),
            ).fetchone()
            if not exists:
                return False
            c.execute("DELETE FROM conversations WHERE session_id=?", (session_id,))
            c.execute("DELETE FROM chat_sessions WHERE id=?", (session_id,))
        return True

    def clear_conversation(self, session_id: str | None = None):
        with self._connect() as c:
            if session_id:
                c.execute("DELETE FROM conversations WHERE session_id=?", (session_id,))
                c.execute("UPDATE chat_sessions SET title='New chat', updated_at=CURRENT_TIMESTAMP WHERE id=?", (session_id,))
            else:
                c.execute("DELETE FROM conversations")
                c.execute("DELETE FROM chat_sessions")
