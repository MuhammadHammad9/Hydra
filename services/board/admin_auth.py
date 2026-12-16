"""Admin authentication for the board: password hash, signed sessions, CSRF, login limiter (D-056).

Standard library only. The Secret holds a salted PBKDF2-SHA256 hash of the admin password, never
the password itself. A login sets a session cookie signed with a key derived from the host key
and the password hash, so a board restart keeps the projector logged in, and changing the
password logs every session out.

Make a hash (asks twice, prints one line for the Secret):

    python admin_auth.py hash
"""

import base64
import hashlib
import hmac
import secrets
import sys
import time
from collections import deque

SCHEME = "pbkdf2_sha256"
ITERATIONS = 600_000  # OWASP Password Storage Cheat Sheet figure for PBKDF2-HMAC-SHA256
MIN_ITERATIONS = 100_000  # the board refuses a weaker hash at start-up
MIN_PASSWORD = 12
MAX_PASSWORD = 256
# Salt of the local-only hash in docker-compose.yml, whose password is published there. The
# board refuses it with K8S_MODE=on so it cannot end up in the cluster's Secret by mistake.
LOCAL_ONLY_SALT = "mmfFW1SsuQ9838OC7BZKxw"
SESSION_SECONDS = 8 * 3600  # one demo day
COOKIE = "storm_admin"
TOKEN_VERSION = "v1"


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def hash_password(password: str, iterations: int = ITERATIONS, salt: bytes | None = None) -> str:
    """Return `pbkdf2_sha256$<iterations>$<salt>$<hash>` (salt and hash in URL-safe base64)."""
    salt = salt if salt is not None else secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    return f"{SCHEME}${iterations}${_b64(salt)}${_b64(digest)}"


def parse_hash(encoded: str) -> tuple[int, bytes, bytes]:
    """Split a stored hash; raise ValueError if it is not one this module wrote."""
    parts = encoded.strip().split("$")
    if len(parts) != 4 or parts[0] != SCHEME:
        raise ValueError(f"expected {SCHEME}$<iterations>$<salt>$<hash>")
    try:
        iterations = int(parts[1])
        salt, digest = _unb64(parts[2]), _unb64(parts[3])
    except ValueError:
        raise ValueError("the iterations, salt or hash field is not valid") from None
    if iterations < MIN_ITERATIONS:
        raise ValueError(f"at least {MIN_ITERATIONS} iterations are required, got {iterations}")
    if len(salt) < 16 or len(digest) != 32:
        raise ValueError("the salt must be at least 16 bytes and the hash 32 bytes")
    return iterations, salt, digest


def verify_password(password: str, encoded: str) -> bool:
    """Constant-time check. Slow on purpose (about 0.3 to 1 s): call it in a worker thread."""
    if not password or len(password) > MAX_PASSWORD:
        return False
    iterations, salt, digest = parse_hash(encoded)
    try:
        raw = password.encode()
    except UnicodeEncodeError:  # a lone surrogate from JSON is a wrong password, not a 500
        return False
    candidate = hashlib.pbkdf2_hmac("sha256", raw, salt, iterations)
    return hmac.compare_digest(candidate, digest)


class Sessions:
    """Stateless signed session tokens: `v1.<expiry>.<nonce>.<signature>`.

    No server-side store, so the projector stays logged in through a board restart and a Redis
    outage (NFR-AV-03, NFR-AV-04). Logout revokes the nonce in memory only; a restart forgets
    that list, so to end every session at once, change the password (the key depends on it).
    """

    def __init__(self, host_key: str, password_hash: str, clock=time.time):
        material = b"tapstorm-admin-session-v1\0" + password_hash.encode()
        self._key = hmac.new(host_key.encode(), material, hashlib.sha256).digest()
        self._clock = clock
        self._revoked: dict[str, float] = {}

    def _sign(self, text: str) -> str:
        return _b64(hmac.new(self._key, text.encode(), hashlib.sha256).digest())

    def issue(self) -> tuple[str, int]:
        expiry = int(self._clock()) + SESSION_SECONDS
        body = f"{TOKEN_VERSION}.{expiry}.{secrets.token_urlsafe(18)}"
        return f"{body}.{self._sign(body)}", expiry

    def verify(self, token: str | None) -> dict | None:
        """Return {"nonce", "expires"} for a good token, else None. Never raises."""
        if not token or len(token) > 200 or not token.isascii():  # compare_digest needs ASCII
            return None
        parts = token.split(".")
        if len(parts) != 4 or parts[0] != TOKEN_VERSION:
            return None
        body = ".".join(parts[:3])
        if not hmac.compare_digest(self._sign(body), parts[3]):
            return None
        try:
            expiry = int(parts[1])
        except ValueError:
            return None
        now = self._clock()
        if expiry <= now or expiry > now + SESSION_SECONDS + 60 or parts[2] in self._revoked:
            return None
        return {"nonce": parts[2], "expires": expiry}

    def csrf(self, nonce: str) -> str:
        """The CSRF token of one session: sent in `X-CSRF-Token` on every admin POST."""
        return self._sign("csrf." + nonce)

    def check_csrf(self, nonce: str, value: str | None) -> bool:
        if not value or len(value) > 100 or not value.isascii():
            return False
        return hmac.compare_digest(self.csrf(nonce), value)

    def revoke(self, token: str | None) -> None:
        session = self.verify(token)
        if session is None:
            return
        now = self._clock()
        self._revoked = {n: e for n, e in self._revoked.items() if e > now}  # forget expired
        self._revoked[session["nonce"]] = session["expires"]


class LoginLimiter:
    """Failed logins: 5 per client in 15 min locks that client for 15 min; 25 from everyone in
    15 min locks the login form for 5 min. Client addresses come from a header a client can
    forge, so the global cap is the real brute-force limit. A logged-in session is not affected.
    """

    PER_CLIENT = 5
    GLOBAL = 25
    WINDOW_S = 900.0
    CLIENT_LOCK_S = 900.0
    GLOBAL_LOCK_S = 300.0
    MAX_CLIENTS = 2000

    def __init__(self):
        self._fails: dict[str, deque] = {}
        self._locked: dict[str, float] = {}
        self._all: deque = deque()
        self._global_until = 0.0

    def _prune(self, now: float) -> None:
        while self._all and self._all[0] < now - self.WINDOW_S:
            self._all.popleft()
        if len(self._fails) > self.MAX_CLIENTS:  # bounded memory under a spray of forged addresses
            since = now - self.WINDOW_S
            self._fails = {c: q for c, q in self._fails.items() if q and q[-1] >= since}
        self._locked = {c: t for c, t in self._locked.items() if t > now}

    def retry_after(self, client: str, now: float) -> int:
        """Seconds until this client may try again; 0 means it may try now."""
        self._prune(now)
        wait = max(self._global_until, self._locked.get(client, 0.0)) - now
        return max(0, int(wait + 0.999))

    def failure(self, client: str, now: float) -> None:
        self._prune(now)
        q = self._fails.setdefault(client, deque())
        while q and q[0] < now - self.WINDOW_S:
            q.popleft()
        q.append(now)
        self._all.append(now)
        if len(q) >= self.PER_CLIENT:
            self._locked[client] = now + self.CLIENT_LOCK_S
            q.clear()
        if len(self._all) >= self.GLOBAL:
            self._global_until = now + self.GLOBAL_LOCK_S
            self._all.clear()

    def success(self, client: str) -> None:
        self._fails.pop(client, None)


def _cli(argv: list[str]) -> int:
    import getpass

    if argv[1:2] != ["hash"]:
        print("usage: python admin_auth.py hash", file=sys.stderr)
        return 2
    first = getpass.getpass("New admin password: ")
    if len(first) < MIN_PASSWORD:
        print(f"Use at least {MIN_PASSWORD} characters.", file=sys.stderr)
        return 1
    if len(first) > MAX_PASSWORD:
        print(f"Use at most {MAX_PASSWORD} characters.", file=sys.stderr)
        return 1
    if getpass.getpass("Repeat it: ") != first:
        print("The two passwords differ.", file=sys.stderr)
        return 1
    print(hash_password(first))
    return 0


if __name__ == "__main__":
    sys.exit(_cli(sys.argv))
