"""Who may do what.

- Without any key, the API only answers to this computer.
- With keys, each key carries a role. The caller proves a role by knowing its
  key; it can never simply claim one.

A browser trades its key for a session cookie, because a page cannot add a
header when it opens a WebSocket. The cookie is unreadable from JavaScript and
is not sent by other sites.
"""

import hmac
import os
import secrets
import time
from urllib.parse import urlsplit

from fastapi import HTTPException
from starlette.requests import HTTPConnection

PERMISSIONS = {
    "viewer": {"read"},
    "engineer": {"read", "simulate", "plan"},
    "admin": {"read", "simulate", "plan", "reset"},
}
LOCAL = {"127.0.0.1", "::1", "localhost"}
COOKIE = "nexus_session"
SESSION_SECONDS = 12 * 3600
MAX_SESSIONS = 1000


def load_keys(env=os.environ):
    """{role: key} from NEXUS_VIEWER_KEY, NEXUS_ENGINEER_KEY and NEXUS_API_KEY (admin)."""
    names = {"viewer": "NEXUS_VIEWER_KEY", "engineer": "NEXUS_ENGINEER_KEY", "admin": "NEXUS_API_KEY"}
    keys = {role: env.get(name, "").strip() for role, name in names.items()}
    keys = {role: key for role, key in keys.items() if key}
    if len(set(keys.values())) < len(keys):
        raise ValueError("two roles share the same key")
    return keys


class Access:
    def __init__(self, keys):
        self.keys = keys
        self.sessions = {}

    def role_of_key(self, provided):
        found = None
        for role, key in self.keys.items():
            if hmac.compare_digest((provided or "").encode(), key.encode()):
                found = role
        return found

    def open_session(self, role):
        now = time.time()
        self.sessions = {t: s for t, s in self.sessions.items() if s[1] > now}
        while len(self.sessions) >= MAX_SESSIONS:
            self.sessions.pop(next(iter(self.sessions)))
        token = secrets.token_urlsafe(32)
        self.sessions[token] = (role, now + SESSION_SECONDS)
        return token

    def role(self, connection: HTTPConnection):
        """Role of an HTTP request or a WebSocket, or None."""
        if not self.keys:
            client = connection.client.host if connection.client else ""
            # the Host check stops a web page from reaching us through its own domain name
            return "admin" if client in LOCAL and connection.url.hostname in LOCAL else None
        header = connection.headers.get("X-API-Key")
        if header is not None:
            return self.role_of_key(header)
        role, expires = self.sessions.get(connection.cookies.get(COOKIE, ""), (None, 0))
        return role if expires > time.time() else None


def same_origin(connection: HTTPConnection):
    """False when a browser reports that another site is calling."""
    origin = connection.headers.get("Origin")
    return origin is None or urlsplit(origin).netloc == connection.headers.get("Host")


def require(action):
    """Dependency: the role found by the middleware must allow ``action``."""

    def check(connection: HTTPConnection):
        role = connection.state.role
        if action not in PERMISSIONS.get(role, set()):
            raise HTTPException(status_code=403, detail=f"the {role} role cannot {action}")
        return role

    return check
