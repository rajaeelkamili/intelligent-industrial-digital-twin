"""Optional API-key security and role helpers."""

import os

API_KEY = os.getenv("NEXUS_API_KEY", "")


def check_key(provided: str) -> bool:
    if not API_KEY:
        return True
    return provided == API_KEY


def role_allowed(role: str, action: str) -> bool:
    perms = {
        "viewer": {"read"},
        "engineer": {"read", "simulate", "replay"},
        "admin": {"read", "simulate", "replay", "reset", "approve"},
    }
    return action in perms.get(role, set())
