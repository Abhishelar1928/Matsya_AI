"""
MatsyaAI Maharashtra — Security, Authentication, RBAC & Rate Limiting.

Stdlib-only cryptographic authentication (PBKDF2-HMAC-SHA256 passwords +
HMAC-SHA256 signed Bearer tokens) + sliding-window rate limiter so no extra
third-party auth dependency is required.
"""

from __future__ import annotations

import base64
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
from threading import Lock
import time
from typing import Any, Dict, Optional

try:
    from backend.app.core.config import settings
    _DEFAULT_AUTH_SECRET = settings.COMMUNITY_AUTH_SECRET
    _DEFAULT_TOKEN_TTL_HOURS = settings.COMMUNITY_TOKEN_TTL_HOURS
    _DEFAULT_RATE_LIMIT = settings.COMMUNITY_RATE_LIMIT_PER_MIN
    _DEFAULT_AUTH_RATE_LIMIT = settings.COMMUNITY_AUTH_RATE_LIMIT_PER_MIN
except ImportError:
    _DEFAULT_AUTH_SECRET = os.environ.get("COMMUNITY_AUTH_SECRET", "matsya-dev-community-secret-change-in-prod")
    _DEFAULT_TOKEN_TTL_HOURS = int(os.environ.get("COMMUNITY_TOKEN_TTL_HOURS", "168"))
    _DEFAULT_RATE_LIMIT = int(os.environ.get("COMMUNITY_RATE_LIMIT_PER_MIN", "60"))
    _DEFAULT_AUTH_RATE_LIMIT = int(os.environ.get("COMMUNITY_AUTH_RATE_LIMIT_PER_MIN", "15"))


PBKDF2_ITERATIONS = 120_000


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(s: str) -> bytes:
    pad = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + pad)


def hash_password(password: str) -> str:
    """Hash a password with random 16-byte salt using PBKDF2-HMAC-SHA256."""
    if not password or len(password) < 6:
        raise ValueError("Password must be at least 6 characters")
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${_b64url_encode(salt)}${_b64url_encode(dk)}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Constant-time verification against a stored PBKDF2 hash."""
    try:
        scheme, iters_s, salt_b64, dk_b64 = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iters = int(iters_s)
        salt = _b64url_decode(salt_b64)
        expected = _b64url_decode(dk_b64)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iters)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def create_access_token(
    user_id: str,
    username: str,
    role: str,
    token_version: int = 1,
    ttl_hours: Optional[int] = None,
    secret: Optional[str] = None,
) -> str:
    """Create a signed HMAC-SHA256 token containing user ID, role, token_version, and expiry."""
    now = datetime.now(timezone.utc)
    hours = ttl_hours if ttl_hours is not None else _DEFAULT_TOKEN_TTL_HOURS
    exp = int((now + timedelta(hours=hours)).timestamp())
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "MATSYA"}, separators=(",", ":")).encode("utf-8"))
    payload = _b64url_encode(
        json.dumps(
            {
                "sub": user_id,
                "username": username,
                "role": role,
                "ver": int(token_version),
                "iat": int(now.timestamp()),
                "exp": exp,
            },
            separators=(",", ":"),
        ).encode("utf-8")
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    key = (secret or _DEFAULT_AUTH_SECRET).encode("utf-8")
    sig = _b64url_encode(hmac.new(key, signing_input, hashlib.sha256).digest())
    return f"{header}.{payload}.{sig}"


def verify_access_token(token: str, secret: Optional[str] = None) -> Dict[str, Any]:
    """Verify signature & expiry and return decoded token claims; raises ValueError if invalid."""
    try:
        header_b64, payload_b64, sig_b64 = token.split(".", 2)
    except ValueError as exc:
        raise ValueError("Malformed access token") from exc

    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    key = (secret or _DEFAULT_AUTH_SECRET).encode("utf-8")
    expected_sig = _b64url_encode(hmac.new(key, signing_input, hashlib.sha256).digest())
    if not hmac.compare_digest(sig_b64, expected_sig):
        raise ValueError("Invalid token signature")

    try:
        claims = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except Exception as exc:
        raise ValueError("Invalid token payload") from exc

    exp = int(claims.get("exp", 0))
    if time.time() >= exp:
        raise ValueError("Access token expired")
    if not claims.get("sub") or claims.get("role") not in ("fisherman", "admin"):
        raise ValueError("Missing required token claims")
    return claims


def strip_jpeg_exif(data: bytes) -> bytes:
    """
    Remove APP1 (EXIF/XMP) and COM metadata segments from JPEG streams so uploaded
    fisherman photos never expose embedded camera GPS coordinates or serial numbers.
    """
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        return data
    out = bytearray(data[:2])
    pos = 2
    n = len(data)
    while pos + 1 < n:
        if data[pos] != 0xFF:
            out.extend(data[pos:])
            break
        while pos < n and data[pos] == 0xFF:
            pos += 1
        if pos >= n:
            break
        marker = data[pos]
        pos += 1
        # Start of Scan (0xDA) or EOI (0xD9): copy remainder verbatim
        if marker in (0xD9, 0xDA):
            out.extend(bytes([0xFF, marker]))
            out.extend(data[pos:])
            break
        # Standalone markers without length
        if marker == 0x00 or (0xD0 <= marker <= 0xD7):
            out.extend(bytes([0xFF, marker]))
            continue
        if pos + 2 > n:
            break
        seg_len = int.from_bytes(data[pos : pos + 2], "big")
        if seg_len < 2 or pos + seg_len > n:
            out.extend(bytes([0xFF, marker]))
            out.extend(data[pos:])
            break
        # Strip APP1 (0xE1 EXIF/XMP), APP2..APP15 camera tags (0xE2..0xEF except ICC? strip all non-JFIF APP>0), and COM (0xFE)
        if marker == 0xFE or (0xE1 <= marker <= 0xEF):
            pos += seg_len
            continue
        out.extend(bytes([0xFF, marker]))
        out.extend(data[pos : pos + seg_len])
        pos += seg_len
    return bytes(out)


def safe_resolve_media_path(storage_path: str, media_root: Path) -> Path:
    """Resolve `storage_path` and verify it stays strictly inside `media_root` (no path traversal)."""
    root_resolved = Path(media_root).resolve()
    target_resolved = Path(storage_path).resolve()
    if not target_resolved.is_relative_to(root_resolved):
        raise ValueError("Media path escapes configured storage root")
    return target_resolved


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding window rate limiter keyed by client/user."""

    def __init__(self, max_requests: int = 60, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: Dict[str, deque] = defaultdict(deque)
        self._lock = Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_requests:
                return False
            q.append(now)
            return True


general_rate_limiter = SlidingWindowRateLimiter(max_requests=_DEFAULT_RATE_LIMIT, window_seconds=60)
auth_rate_limiter = SlidingWindowRateLimiter(max_requests=_DEFAULT_AUTH_RATE_LIMIT, window_seconds=60)
