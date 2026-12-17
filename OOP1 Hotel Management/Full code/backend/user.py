"""Staff user with salted, hashed passwords and simple role-based permissions."""
import hashlib
import hmac
import os

from utils import NotFoundError, ValidationError, require_text

ROLES = ("Admin", "Receptionist")
PERMISSIONS = {
    "Admin": {"read", "write", "delete", "reports", "manage_users"},
    "Receptionist": {"read", "write", "reports"},
}
_ITERATIONS = 200_000


def _hash(password, salt_hex):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                               bytes.fromhex(salt_hex), _ITERATIONS).hex()


class User:
    def __init__(self, db, username, role="Receptionist", password_hash="", salt="", user_id=None):
        self.db = db
        self.user_id, self.username, self.role = user_id, username, role
        self._hash, self._salt = password_hash, salt
        self.is_authenticated = False

    def login(self, password):
        ok = hmac.compare_digest(_hash(password, self._salt), self._hash)
        self.is_authenticated = ok
        return ok

    def logout(self):
        self.is_authenticated = False

    def authorize(self, permission):
        return self.is_authenticated and permission in PERMISSIONS.get(self.role, set())

    @classmethod
    def create(cls, db, username, password, role="Receptionist"):
        username = require_text(username, "Username", 50)
        if len(password) < 6:
            raise ValidationError("Password must be at least 6 characters.")
        if role not in ROLES:
            raise ValidationError(f"Role must be one of: {', '.join(ROLES)}.")
        if db.query_one("SELECT user_id FROM users WHERE username = %s", (username,)):
            raise ValidationError("That username is already taken.")
        salt = os.urandom(16).hex()
        pw_hash = _hash(password, salt)
        user_id = db.execute(
            "INSERT INTO users (username, password_hash, salt, role) VALUES (%s, %s, %s, %s)",
            (username, pw_hash, salt, role))
        return cls(db, username, role, pw_hash, salt, user_id)

    @classmethod
    def find(cls, db, username):
        row = db.query_one("SELECT * FROM users WHERE username = %s", (username.strip(),))
        if not row:
            raise NotFoundError("Unknown username.")
        return cls(db, row["username"], row["role"], row["password_hash"], row["salt"],
                   row["user_id"])

    @staticmethod
    def count(db):
        return db.query_one("SELECT COUNT(*) AS n FROM users")["n"]
