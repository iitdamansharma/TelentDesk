import hashlib
import hmac
import secrets
import time

SESSION_COOKIE = 'hrms_session'
SESSION_SECONDS = 12 * 60 * 60
PBKDF2_ITERATIONS = 600_000


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, PBKDF2_ITERATIONS)
    return f'pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}'


def verify_password(password: str, stored: str) -> bool:
    scheme, rounds, salt, expected = stored.split('$')
    if scheme != 'pbkdf2_sha256':
        return False
    digest = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), bytes.fromhex(salt), int(rounds))
    return hmac.compare_digest(digest, bytes.fromhex(expected))


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


def start_session(db, user_id: int, previous: str | None) -> str:
    current = int(time.time())
    db.execute('DELETE FROM sessions WHERE expires_at <= ?', (current,))
    if previous:
        db.execute('DELETE FROM sessions WHERE token_hash = ?', (token_hash(previous),))
    token = secrets.token_urlsafe(32)
    db.execute(
        'INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)',
        (token_hash(token), user_id, current + SESSION_SECONDS),
    )
    return token
