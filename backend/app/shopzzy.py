"""Everything that should end up calling Shopzzy's existing backend: OTP SMS, store and product creation.

shortcut: these write to the local database because Shopzzy's own APIs aren't known yet; swap each function's
body for a call to the real service once they are. The flow code only calls these functions.
"""
import hashlib
import json
import logging
import os
import re
import secrets
import sqlite3
import time

from . import db, rules

log = logging.getLogger("shopzzy")
OTP_TTL, OTP_RESEND_AFTER, OTP_MAX_ATTEMPTS = 300, 30, 5
# shortcut: .invalid never resolves, so test links can't land on a real site; use the link Shopzzy's API returns.
STORE_BASE_URL = os.environ.get("SHOPZZY_STORE_BASE_URL", "https://shopzzy-placeholder.invalid/")


def _otp_hash(phone: str, code: str) -> str:
    return hashlib.sha256(f"{os.environ.get('SHOPZZY_SECRET', 'dev')}:{phone}:{code}".encode()).hexdigest()


def send_otp(phone: str) -> str | None:
    """The code sent, or None if asked again too soon."""
    now = time.time()
    with db.conn() as c:
        row = c.execute("select sent_at from otps where phone = ?", (phone,)).fetchone()
        if row and now - row["sent_at"] < OTP_RESEND_AFTER:
            return None
        code = f"{secrets.randbelow(10**6):06d}"
        c.execute("insert or replace into otps values (?, ?, ?, 0, ?)", (phone, _otp_hash(phone, code), now + OTP_TTL, now))
    if os.environ.get("SHOPZZY_DEV") == "1":
        log.warning("DEV OTP for %s: %s", phone, code)
    else:
        raise RuntimeError("No SMS provider configured: connect Shopzzy's OTP service in shopzzy.send_otp")
    return code


def verify_otp(phone: str, code: str) -> bool:
    with db.conn() as c:
        row = c.execute("select * from otps where phone = ?", (phone,)).fetchone()
        if not row or row["expires_at"] < time.time() or row["attempts"] >= OTP_MAX_ATTEMPTS:
            return False
        if not secrets.compare_digest(row["code_hash"], _otp_hash(phone, code.strip())):
            c.execute("update otps set attempts = attempts + 1 where phone = ?", (phone,))
            return False
        c.execute("delete from otps where phone = ?", (phone,))
    return True


def _name_key(name: str) -> str:
    return re.sub(r"\W+", "", name.lower())


def store_name_taken(name: str, phone: str) -> bool:
    with db.conn() as c:
        row = c.execute("select phone from stores where name_key = ?", (_name_key(name),)).fetchone()
    return bool(row) and row["phone"] != phone


def create_store(phone: str, fields: dict) -> dict:
    """Idempotent per phone: a retried request returns the store already made."""
    with db.conn() as c:
        row = c.execute("select data from stores where phone = ?", (phone,)).fetchone()
        if row:
            d = json.loads(row["data"])
            return {k: d[k] for k in ("slug", "link", "name")}
        base = slug = rules.slugify(fields["store_name"]) or "store"
        n = 1
        while c.execute("select 1 from stores where slug = ?", (slug,)).fetchone():
            n += 1
            slug = f"{base}-{n}"
        store = {"slug": slug, "link": STORE_BASE_URL + slug, "name": fields["store_name"]}
        try:
            c.execute("insert into stores values (?, ?, ?, ?, ?)",
                      (slug, _name_key(fields["store_name"]), phone, json.dumps({**store, "fields": fields}), time.time()))
        except sqlite3.IntegrityError:  # name taken between the check and now
            raise ValueError("name_taken")
    return store


def create_product(store_slug: str, product: dict) -> None:
    with db.conn() as c:
        c.execute("insert into products (store_slug, data, created_at) values (?, ?, ?)",
                  (store_slug, json.dumps(product), time.time()))
