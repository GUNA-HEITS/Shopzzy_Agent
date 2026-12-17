"""SQLite storage. shortcut: SQLite is fine for one server; move to PostgreSQL before running several instances."""
import json
import os
import sqlite3
import time
from contextlib import contextmanager

SCHEMA = """
create table if not exists sessions (phone text primary key, token text unique, data text not null, updated_at real);
create table if not exists otps (phone text primary key, code_hash text, expires_at real, attempts int, sent_at real);
create table if not exists stores (slug text primary key, name_key text unique, phone text unique, data text, created_at real);
create table if not exists products (id integer primary key, store_slug text, data text, created_at real);
create table if not exists pincode_cache (pincode text primary key, data text, fetched_at real);
"""


@contextmanager
def conn():
    c = sqlite3.connect(os.environ.get("SHOPZZY_DB", "shopzzy.db"))
    c.row_factory = sqlite3.Row
    try:
        c.executescript(SCHEMA)
        yield c
        c.commit()
    finally:
        c.close()


def load_session(token: str) -> dict | None:
    with conn() as c:
        row = c.execute("select data from sessions where token = ?", (token,)).fetchone()
    return json.loads(row["data"]) if row else None


def load_session_by_phone(phone: str) -> tuple[dict, str] | None:
    with conn() as c:
        row = c.execute("select data, token from sessions where phone = ?", (phone,)).fetchone()
    return (json.loads(row["data"]), row["token"]) if row else None


def save_session(s: dict, token: str | None = None) -> None:
    with conn() as c:
        if token:
            c.execute("insert into sessions values (?, ?, ?, ?) on conflict(phone) do update set token = excluded.token, "
                      "data = excluded.data, updated_at = excluded.updated_at", (s["phone"], token, json.dumps(s), time.time()))
        else:
            c.execute("update sessions set data = ?, updated_at = ? where phone = ?", (json.dumps(s), time.time(), s["phone"]))
