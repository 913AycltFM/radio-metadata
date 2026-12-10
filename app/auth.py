from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from app.database import db_connection

PASSWORD_ITERATIONS = 600_000

def _hash(password: str, salt: bytes, iterations: int = PASSWORD_ITERATIONS) -> str:
    return hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, iterations).hex()

def admin_exists() -> bool:
    try:
        with db_connection() as connection:
            return connection.execute('SELECT 1 FROM admin_users LIMIT 1').fetchone() is not None
    except Exception:
        return False

def create_admin(username: str, password: str) -> bool:
    salt = secrets.token_bytes(32)
    digest = _hash(password, salt)
    with db_connection() as connection:
        connection.execute('BEGIN IMMEDIATE')
        if connection.execute('SELECT 1 FROM admin_users LIMIT 1').fetchone():
            return False
        connection.execute('INSERT INTO admin_users (username,password_hash,salt,iterations) VALUES (?,?,?,?)',
                           (username.strip().lower(), digest, salt.hex(), PASSWORD_ITERATIONS))
    return True

def verify_admin(username: str, password: str) -> bool:
    with db_connection() as connection:
        row = connection.execute('SELECT password_hash,salt,iterations FROM admin_users WHERE username=?',
                                  (username.strip().lower(),)).fetchone()
    if not row:
        _hash(password, bytes(32))
        return False
    candidate = _hash(password, bytes.fromhex(row['salt']), int(row['iterations']))
    return secrets.compare_digest(candidate, row['password_hash'])

def create_session(username: str) -> str:
    token = secrets.token_urlsafe(48)
    digest = hashlib.sha256(token.encode()).hexdigest()
    expires = (datetime.now(timezone.utc) + timedelta(hours=12)).isoformat()
    with db_connection() as connection:
        connection.execute('DELETE FROM auth_sessions WHERE expires_at <= ?', (datetime.now(timezone.utc).isoformat(),))
        connection.execute('INSERT INTO auth_sessions (token_hash,username,expires_at) VALUES (?,?,?)',
                           (digest, username.strip().lower(), expires))
    return token

def session_username(token: str | None) -> str | None:
    if not token:
        return None
    digest = hashlib.sha256(token.encode()).hexdigest()
    now = datetime.now(timezone.utc).isoformat()
    with db_connection() as connection:
        row = connection.execute('SELECT username,expires_at FROM auth_sessions WHERE token_hash=?', (digest,)).fetchone()
        if not row:
            return None
        if row['expires_at'] <= now:
            connection.execute('DELETE FROM auth_sessions WHERE token_hash=?', (digest,))
            return None
        return str(row['username'])

def delete_session(token: str | None) -> None:
    if token:
        digest = hashlib.sha256(token.encode()).hexdigest()
        with db_connection() as connection:
            connection.execute('DELETE FROM auth_sessions WHERE token_hash=?', (digest,))