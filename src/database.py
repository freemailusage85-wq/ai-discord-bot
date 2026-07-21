"""
SQLite database manager for economy, warnings, and custom commands.
"""

import sqlite3
import json
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger("discord_bot.database")

DB_PATH = Path(__file__).parent.parent / "data" / "bot.db"


def get_db() -> sqlite3.Connection:
    """Get a database connection with row factory."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    """Create all tables if they don't exist."""
    conn = get_db()
    try:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS economy (
                user_id INTEGER PRIMARY KEY,
                guild_id INTEGER NOT NULL,
                balance INTEGER DEFAULT 0,
                last_daily TEXT
            );

            CREATE TABLE IF NOT EXISTS warnings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                guild_id INTEGER NOT NULL,
                moderator_id INTEGER NOT NULL,
                reason TEXT,
                timestamp TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS custom_commands (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                response TEXT NOT NULL,
                created_by INTEGER,
                created_at TEXT DEFAULT (datetime('now')),
                UNIQUE(guild_id, name)
            );

            CREATE TABLE IF NOT EXISTS welcome_settings (
                guild_id INTEGER PRIMARY KEY,
                enabled INTEGER DEFAULT 1,
                channel_id INTEGER,
                welcome_message TEXT,
                leave_message TEXT
            );

            CREATE TABLE IF NOT EXISTS mod_settings (
                guild_id INTEGER PRIMARY KEY,
                log_channel_id INTEGER,
                auto_delete_bad_words INTEGER DEFAULT 1
            );
        """)
        conn.commit()
    finally:
        conn.close()


# ── Economy ──

def get_balance(user_id: int, guild_id: int) -> int:
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT balance FROM economy WHERE user_id = ? AND guild_id = ?",
            (user_id, guild_id),
        ).fetchone()
        return row["balance"] if row else 0
    finally:
        conn.close()


def set_balance(user_id: int, guild_id: int, amount: int):
    conn = get_db()
    try:
        conn.execute(
            """INSERT INTO economy (user_id, guild_id, balance)
               VALUES (?, ?, ?)
               ON CONFLICT(user_id) DO UPDATE SET balance = ?""",
            (user_id, guild_id, amount, amount),
        )
        conn.commit()
    finally:
        conn.close()


def add_coins(user_id: int, guild_id: int, amount: int) -> int:
    current = get_balance(user_id, guild_id)
    new_balance = current + amount
    set_balance(user_id, guild_id, new_balance)
    return new_balance


def remove_coins(user_id: int, guild_id: int, amount: int) -> int:
    current = get_balance(user_id, guild_id)
    new_balance = max(0, current - amount)
    set_balance(user_id, guild_id, new_balance)
    return new_balance


def get_last_daily(user_id: int, guild_id: int) -> Optional[str]:
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT last_daily FROM economy WHERE user_id = ? AND guild_id = ?",
            (user_id, guild_id),
        ).fetchone()
        return row["last_daily"] if row and row["last_daily"] else None
    finally:
        conn.close()


def set_last_daily(user_id: int, guild_id: int, timestamp: str):
    conn = get_db()
    try:
        conn.execute(
            """INSERT INTO economy (user_id, guild_id, balance, last_daily)
               VALUES (?, ?, 0, ?)
               ON CONFLICT(user_id) DO UPDATE SET last_daily = ?""",
            (user_id, guild_id, timestamp, timestamp),
        )
        conn.commit()
    finally:
        conn.close()


def get_leaderboard(guild_id: int, limit: int = 10) -> list:
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT user_id, balance FROM economy WHERE guild_id = ? ORDER BY balance DESC LIMIT ?",
            (guild_id, limit),
        ).fetchall()
        return [{"user_id": r["user_id"], "balance": r["balance"]} for r in rows]
    finally:
        conn.close()


# ── Warnings ──

def add_warning(user_id: int, guild_id: int, moderator_id: int, reason: str) -> int:
    conn = get_db()
    try:
        cur = conn.execute(
            "INSERT INTO warnings (user_id, guild_id, moderator_id, reason) VALUES (?, ?, ?, ?)",
            (user_id, guild_id, moderator_id, reason),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def get_warnings(user_id: int, guild_id: int) -> list:
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT * FROM warnings WHERE user_id = ? AND guild_id = ? ORDER BY timestamp DESC",
            (user_id, guild_id),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def clear_warnings(user_id: int, guild_id: int):
    conn = get_db()
    try:
        conn.execute(
            "DELETE FROM warnings WHERE user_id = ? AND guild_id = ?",
            (user_id, guild_id),
        )
        conn.commit()
    finally:
        conn.close()


# ── Custom Commands ──

def set_custom_command(guild_id: int, name: str, response: str, created_by: int):
    conn = get_db()
    try:
        conn.execute(
            """INSERT INTO custom_commands (guild_id, name, response, created_by)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(guild_id, name) DO UPDATE SET response = ?, created_by = ?""",
            (guild_id, name, response, created_by, response, created_by),
        )
        conn.commit()
    finally:
        conn.close()


def delete_custom_command(guild_id: int, name: str) -> bool:
    conn = get_db()
    try:
        cur = conn.execute(
            "DELETE FROM custom_commands WHERE guild_id = ? AND name = ?",
            (guild_id, name),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def get_custom_command(guild_id: int, name: str) -> Optional[dict]:
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT * FROM custom_commands WHERE guild_id = ? AND name = ?",
            (guild_id, name),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_all_custom_commands(guild_id: int) -> list:
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT * FROM custom_commands WHERE guild_id = ? ORDER BY name",
            (guild_id,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# ── Welcome Settings ──

def set_welcome_settings(
    guild_id: int,
    enabled: bool = True,
    channel_id: int = None,
    welcome_message: str = None,
    leave_message: str = None,
):
    conn = get_db()
    try:
        existing = conn.execute(
            "SELECT * FROM welcome_settings WHERE guild_id = ?", (guild_id,)
        ).fetchone()

        if existing:
            conn.execute(
                """UPDATE welcome_settings
                   SET enabled = ?, channel_id = COALESCE(?, channel_id),
                       welcome_message = COALESCE(?, welcome_message),
                       leave_message = COALESCE(?, leave_message)
                   WHERE guild_id = ?""",
                (int(enabled), channel_id, welcome_message, leave_message, guild_id),
            )
        else:
            conn.execute(
                """INSERT INTO welcome_settings (guild_id, enabled, channel_id, welcome_message, leave_message)
                   VALUES (?, ?, ?, ?, ?)""",
                (guild_id, int(enabled), channel_id, welcome_message, leave_message),
            )
        conn.commit()
    finally:
        conn.close()


def get_welcome_settings(guild_id: int) -> Optional[dict]:
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT * FROM welcome_settings WHERE guild_id = ?", (guild_id,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


# ── Mod Settings ──

def set_mod_settings(guild_id: int, log_channel_id: int = None, auto_delete: bool = None):
    conn = get_db()
    try:
        existing = conn.execute(
            "SELECT * FROM mod_settings WHERE guild_id = ?", (guild_id,)
        ).fetchone()

        if existing:
            updates = []
            params = []
            if log_channel_id is not None:
                updates.append("log_channel_id = ?")
                params.append(log_channel_id)
            if auto_delete is not None:
                updates.append("auto_delete_bad_words = ?")
                params.append(int(auto_delete))
            if updates:
                params.append(guild_id)
                conn.execute(
                    f"UPDATE mod_settings SET {', '.join(updates)} WHERE guild_id = ?",
                    params,
                )
        else:
            conn.execute(
                """INSERT INTO mod_settings (guild_id, log_channel_id, auto_delete_bad_words)
                   VALUES (?, ?, ?)""",
                (guild_id, log_channel_id, int(auto_delete) if auto_delete is not None else 1),
            )
        conn.commit()
    finally:
        conn.close()


def get_mod_settings(guild_id: int) -> Optional[dict]:
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT * FROM mod_settings WHERE guild_id = ?", (guild_id,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()
