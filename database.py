"""
траваVPN — База данных SQLite
Хранит пользователей, подписки, конфиги
"""

import sqlite3
import logging
from datetime import datetime, timedelta
from typing import Optional, List, Dict

log = logging.getLogger(__name__)


class Database:
    def __init__(self, db_path: str = "travavpn.db"):
        self.db_path = db_path
        self._init_db()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._conn() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS users (
                    id          INTEGER PRIMARY KEY,
                    username    TEXT DEFAULT '',
                    full_name   TEXT DEFAULT '',
                    created_at  TEXT DEFAULT (datetime('now')),
                    last_seen   TEXT DEFAULT (datetime('now'))
                );

                CREATE TABLE IF NOT EXISTS subscriptions (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id         INTEGER UNIQUE,
                    plan            TEXT DEFAULT 'basic',
                    traffic_gb      INTEGER DEFAULT 30,
                    traffic_used_gb REAL DEFAULT 0,
                    expires_at      TEXT,
                    is_active       INTEGER DEFAULT 1,
                    created_at      TEXT DEFAULT (datetime('now')),
                    FOREIGN KEY (user_id) REFERENCES users(id)
                );

                CREATE TABLE IF NOT EXISTS configs (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id     INTEGER UNIQUE,
                    config_str  TEXT,
                    sub_link    TEXT DEFAULT '',
                    server      TEXT DEFAULT 'stockholm',
                    created_at  TEXT DEFAULT (datetime('now')),
                    FOREIGN KEY (user_id) REFERENCES users(id)
                );

                CREATE TABLE IF NOT EXISTS payments (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id     INTEGER,
                    amount      REAL,
                    plan        TEXT,
                    status      TEXT DEFAULT 'pending',
                    created_at  TEXT DEFAULT (datetime('now')),
                    FOREIGN KEY (user_id) REFERENCES users(id)
                );
            """)
        log.info("✅ База данных инициализирована")

    # ── Пользователи ──────────────────────────────────────────

    def add_user(self, user_id: int, username: str, full_name: str):
        with self._conn() as conn:
            conn.execute("""
                INSERT INTO users (id, username, full_name)
                VALUES (?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    username  = excluded.username,
                    full_name = excluded.full_name,
                    last_seen = datetime('now')
            """, (user_id, username, full_name))

    def get_all_users(self) -> List[int]:
        with self._conn() as conn:
            rows = conn.execute("SELECT id FROM users").fetchall()
            return [r["id"] for r in rows]

    def get_stats(self) -> Dict:
        with self._conn() as conn:
            total  = conn.execute("SELECT COUNT(*) as c FROM users").fetchone()["c"]
            active = conn.execute("SELECT COUNT(*) as c FROM subscriptions WHERE is_active=1").fetchone()["c"]
            today  = conn.execute("SELECT COUNT(*) as c FROM users WHERE date(created_at)=date('now')").fetchone()["c"]
        return {"total_users": total, "active_subs": active, "today_users": today}

    # ── Подписки ──────────────────────────────────────────────

    def activate_subscription(self, user_id: int, plan: str, days: int, traffic_gb: int):
        expires = (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")
        with self._conn() as conn:
            conn.execute("""
                INSERT INTO subscriptions (user_id, plan, traffic_gb, expires_at, is_active)
                VALUES (?, ?, ?, ?, 1)
                ON CONFLICT(user_id) DO UPDATE SET
                    plan       = excluded.plan,
                    traffic_gb = excluded.traffic_gb,
                    expires_at = excluded.expires_at,
                    is_active  = 1
            """, (user_id, plan, traffic_gb, expires))

    def get_subscription(self, user_id: int) -> Optional[Dict]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM subscriptions WHERE user_id=? AND is_active=1",
                (user_id,)
            ).fetchone()
            if not row:
                return None
            d = dict(row)
            # Считаем days_left
            if d.get("expires_at"):
                try:
                    exp = datetime.strptime(d["expires_at"], "%Y-%m-%d")
                    d["days_left"] = max(0, (exp - datetime.now()).days)
                    d["expires_fmt"] = exp.strftime("%d.%m.%Y")
                except Exception:
                    d["days_left"] = "—"
            return d

    def deactivate_expired(self):
        with self._conn() as conn:
            conn.execute("""
                UPDATE subscriptions SET is_active=0
                WHERE expires_at < date('now')
            """)

    # ── Конфиги ───────────────────────────────────────────────

    def set_config(self, user_id: int, config_str: str, sub_link: str = "", server: str = "stockholm"):
        with self._conn() as conn:
            conn.execute("""
                INSERT INTO configs (user_id, config_str, sub_link, server)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    config_str = excluded.config_str,
                    sub_link   = excluded.sub_link,
                    server     = excluded.server
            """, (user_id, config_str, sub_link, server))

    def get_config(self, user_id: int) -> Optional[str]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT config_str FROM configs WHERE user_id=?", (user_id,)
            ).fetchone()
            return row["config_str"] if row else None

    def get_sub_link(self, user_id: int) -> Optional[str]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT sub_link FROM configs WHERE user_id=?", (user_id,)
            ).fetchone()
            return row["sub_link"] if row else None

    # ── Платежи ───────────────────────────────────────────────

    def add_payment(self, user_id: int, amount: float, plan: str) -> int:
        with self._conn() as conn:
            cur = conn.execute(
                "INSERT INTO payments (user_id, amount, plan) VALUES (?, ?, ?)",
                (user_id, amount, plan)
            )
            return cur.lastrowid

    def confirm_payment(self, payment_id: int):
        with self._conn() as conn:
            conn.execute(
                "UPDATE payments SET status='paid' WHERE id=?", (payment_id,)
            )

    def save_payment_id(self, user_id: int, payment_id: str, plan: str):
        with self._conn() as conn:
            conn.execute("""
                INSERT INTO payments (user_id, amount, plan, status)
                VALUES (?, 0, ?, 'pending')
                ON CONFLICT DO NOTHING
            """, (user_id, plan))
            conn.execute(
                "UPDATE payments SET status=? WHERE user_id=? AND plan=? AND status='pending'",
                (payment_id, user_id, plan)
            )

    def get_payment_by_id(self, payment_id: str) -> dict | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM payments WHERE status=?", (payment_id,)
            ).fetchone()
            return dict(row) if row else None

