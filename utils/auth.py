"""Authentication, password hashing, and session management helpers for FinSight AI."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import time
from typing import Any

import streamlit as st

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_SECONDS = 60


def hash_password(password: str) -> str:
    """Hash a plaintext password using salted scrypt (never stores plaintext)."""
    if not isinstance(password, str) or not password:
        raise ValueError("Password cannot be empty.")
    salt = secrets.token_bytes(16)
    n, r, p = 16384, 8, 1
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=n,
        r=r,
        p=p,
        dklen=32,
    )
    return f"scrypt${n}${r}${p}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored salted scrypt hash."""
    if not password or not stored_hash:
        return False
    try:
        parts = stored_hash.split("$")
        if len(parts) != 6 or parts[0] != "scrypt":
            return False
        n = int(parts[1])
        r = int(parts[2])
        p = int(parts[3])
        salt = bytes.fromhex(parts[4])
        expected = bytes.fromhex(parts[5])
        computed = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=n,
            r=r,
            p=p,
            dklen=len(expected),
        )
        return hmac.compare_digest(computed, expected)
    except (ValueError, TypeError):
        return False


def validate_name(name: str) -> str:
    """Validate and normalize a user's display name."""
    clean = " ".join((name or "").strip().split())
    if len(clean) < 2:
        raise ValueError("Full name must be at least 2 characters long.")
    if len(clean) > 80:
        raise ValueError("Full name must be 80 characters or fewer.")
    return clean


def validate_email(email: str) -> str:
    """Validate and normalize an email address."""
    clean = (email or "").strip().lower()
    if not clean or len(clean) > 254 or not EMAIL_REGEX.match(clean):
        raise ValueError("Please enter a valid email address.")
    return clean


def validate_password_strength(password: str) -> None:
    """Enforce baseline password complexity requirements."""
    if not isinstance(password, str) or len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if len(password) > 128:
        raise ValueError("Password must be 128 characters or fewer.")
    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
        raise ValueError("Password must include at least one letter and one number.")


def validate_registration_inputs(
    name: str,
    email: str,
    password: str,
    confirm_password: str,
) -> tuple[str, str]:
    """Validate registration fields and return normalized (name, email)."""
    clean_name = validate_name(name)
    clean_email = validate_email(email)
    validate_password_strength(password)
    if password != confirm_password:
        raise ValueError("Passwords do not match.")
    return clean_name, clean_email


def get_current_user() -> dict[str, Any] | None:
    """Return the currently authenticated user profile from session state."""
    user = st.session_state.get("auth_user")
    if isinstance(user, dict) and isinstance(user.get("id"), int) and user["id"] > 0:
        return user
    return None


def get_current_user_id() -> int | None:
    """Return the authenticated user's integer ID, or None if logged out."""
    user = get_current_user()
    return int(user["id"]) if user else None


def set_authenticated_user(user: dict[str, Any]) -> None:
    """Store sanitized user session details (excluding password hashes)."""
    st.session_state["auth_user"] = {
        "id": int(user["id"]),
        "name": str(user["name"]),
        "email": str(user["email"]),
        "created_at": str(user.get("created_at", "")),
        "session_token": secrets.token_hex(16),
    }
    reset_failed_logins()


def logout_user() -> None:
    """Clear the active user session and cached UI filter states."""
    keys_to_clear = [
        k
        for k in list(st.session_state.keys())
        if k == "auth_user"
        or k.startswith("tx_")
        or k.startswith("ana_")
        or k.startswith("rep_")
        or k.startswith("manage_")
        or k.startswith("edit_")
        or k.startswith("confirm_")
        or k.startswith("del_")
    ]
    for key in keys_to_clear:
        st.session_state.pop(key, None)


def is_login_locked() -> tuple[bool, int]:
    """Check whether repeated failed logins have triggered a temporary cooldown."""
    locked_until = float(st.session_state.get("auth_locked_until", 0.0) or 0.0)
    remaining = int(locked_until - time.time())
    if remaining > 0:
        return True, remaining
    if locked_until > 0:
        st.session_state["auth_locked_until"] = 0.0
        st.session_state["auth_failed_attempts"] = 0
    return False, 0


def record_failed_login() -> int:
    """Increment failed login counter and apply cooldown after threshold."""
    attempts = int(st.session_state.get("auth_failed_attempts", 0) or 0) + 1
    st.session_state["auth_failed_attempts"] = attempts
    if attempts >= MAX_LOGIN_ATTEMPTS:
        st.session_state["auth_locked_until"] = time.time() + LOCKOUT_SECONDS
    return attempts


def reset_failed_logins() -> None:
    """Reset failed login tracking after a successful sign-in."""
    st.session_state.pop("auth_failed_attempts", None)
    st.session_state.pop("auth_locked_until", None)
