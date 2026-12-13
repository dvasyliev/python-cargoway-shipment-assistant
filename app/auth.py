"""Sign-in with a six-digit code sent by email. The server, not the browser, decides who the customer is."""

import hashlib
import hmac
import os
import secrets
import smtplib
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from pathlib import Path

from app import db

CODE_TTL = timedelta(minutes=10)
MAX_ATTEMPTS = 5


SECRET_FILE = Path(__file__).resolve().parent.parent / "data" / ".session_secret"
PLACEHOLDERS = {"", "change-me-to-a-long-random-text", "demo-session-secret-change-me"}


def session_secret() -> str:
    """The key that signs the session cookie and the code hashes.

    A real SESSION_SECRET from the environment wins. When it is missing or still the placeholder,
    the app makes a random key on the first start and keeps it in a git-ignored file,
    so nobody edits the settings file and the key stays the same after a restart.
    """
    value = os.environ.get("SESSION_SECRET", "").strip()
    if value not in PLACEHOLDERS:
        return value
    if SECRET_FILE.exists():
        return SECRET_FILE.read_text().strip()
    value = secrets.token_urlsafe(48)
    SECRET_FILE.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(SECRET_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)  # only the owner can read it
    with os.fdopen(fd, "w") as file:
        file.write(value)
    return value


def hash_code(email: str, code: str) -> str:
    """A hash with a server secret, so a leaked table does not give the codes back."""
    secret = session_secret()
    return hmac.new(secret.encode(), f"{email}:{code}".encode(), hashlib.sha256).hexdigest()


def deliver(email: str, code: str) -> None:
    """CODE_DELIVERY=mailpit sends a real email to the local mail server; log prints the code to the server log."""
    if os.environ.get("CODE_DELIVERY", "mailpit") == "log":
        print(f"sign-in code for {email}: {code}", flush=True)
        return
    message = EmailMessage()
    message["From"] = "assistant@cargoway.example"
    message["To"] = email
    message["Subject"] = f"Your Cargoway code: {code}"
    message.set_content(f"Your code is {code}. It works for 10 minutes and only once.")
    with smtplib.SMTP(os.environ.get("SMTP_HOST", "localhost"), int(os.environ.get("SMTP_PORT", "1025")), timeout=10) as smtp:
        smtp.send_message(message)


def request_code(email: str) -> None:
    """Send a code to a known email. An unknown email gets the same answer and no mail."""
    email = email.strip().lower()
    with db.connect() as conn:
        if conn.execute("SELECT 1 FROM customers WHERE email = %s", (email,)).fetchone() is None:
            return
        code = f"{secrets.randbelow(10**6):06d}"
        conn.execute(
            "INSERT INTO login_codes (email, code_hash, expires_at) VALUES (%s, %s, %s)",
            (email, hash_code(email, code), datetime.now(UTC) + CODE_TTL),
        )
    deliver(email, code)


def verify_code(email: str, code: str) -> dict | None:
    """The customer for a right, fresh, unused code; otherwise None."""
    email = email.strip().lower()
    with db.connect() as conn:
        row = conn.execute(
            "SELECT id, code_hash, expires_at, attempts FROM login_codes "
            "WHERE email = %s AND used = FALSE ORDER BY id DESC LIMIT 1",
            (email,),
        ).fetchone()
        if row is None:
            return None
        code_id, code_hash, expires_at, attempts = row
        if expires_at < datetime.now(UTC) or attempts >= MAX_ATTEMPTS:
            return None
        conn.execute("UPDATE login_codes SET attempts = attempts + 1 WHERE id = %s", (code_id,))
        if not hmac.compare_digest(code_hash, hash_code(email, code.strip())):
            return None
        conn.execute("UPDATE login_codes SET used = TRUE WHERE id = %s", (code_id,))
        customer = conn.execute("SELECT customer_id, role FROM customers WHERE email = %s", (email,)).fetchone()
    return {"email": email, "customer_id": customer[0], "role": customer[1]} if customer else None
