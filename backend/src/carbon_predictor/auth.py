"""Stdlib scrypt password hashing + RFC 7519 HS256 JWT helpers with CSRF Origin check.

Avoids passlib (broken on Python 3.12 + modern bcrypt) and requires zero external crypto deps.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
import time
from typing import Any

from fastapi import HTTPException, Request, Response

from carbon_predictor.config import JWT_SECRET_PATH
from carbon_predictor.db import get_user_by_id

logger = logging.getLogger("carbon_auth")

SESSION_COOKIE_NAME = "gatimetric_session"
TOKEN_TTL_SECONDS = 7 * 24 * 3600  # 7 days
SCRYPT_N = 16384
SCRYPT_R = 8
SCRYPT_P = 1


def _is_production() -> bool:
    return os.getenv("APP_ENV", "").strip().lower() in {"prod", "production"}


def _get_jwt_secret() -> bytes:
    env_secret = os.getenv("JWT_SECRET")
    if _is_production():
        if not env_secret or len(env_secret) < 32:
            raise RuntimeError("Production requires JWT_SECRET of at least 32 characters.")
        return env_secret.encode("utf-8")
    if env_secret and len(env_secret) >= 16:
        return env_secret.encode("utf-8")
    JWT_SECRET_PATH.parent.mkdir(parents=True, exist_ok=True)
    if JWT_SECRET_PATH.exists():
        stored = JWT_SECRET_PATH.read_text(encoding="utf-8").strip()
        if len(stored) >= 32:
            return stored.encode("utf-8")
    generated = secrets.token_urlsafe(48)
    JWT_SECRET_PATH.write_text(generated, encoding="utf-8")
    logger.warning(
        "JWT_SECRET env var not set; generated persistent local secret at %s. "
        "Set JWT_SECRET explicitly in production.",
        JWT_SECRET_PATH,
    )
    return generated.encode("utf-8")


def hash_password(password: str) -> str:
    """Hash password with memory-hard scrypt and a per-user 16-byte random salt."""
    raw = password.encode("utf-8")
    if len(raw) > 72:
        raise ValueError("Password must be 72 UTF-8 bytes or fewer.")
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(raw, salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P, dklen=32)
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify password against stored scrypt hash in constant time."""
    try:
        scheme, n_s, r_s, p_s, salt_hex, dk_hex = stored_hash.split("$")
        if scheme != "scrypt":
            return False
        raw = password.encode("utf-8")
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(dk_hex)
        candidate = hashlib.scrypt(
            raw, salt=salt, n=int(n_s), r=int(r_s), p=int(p_s), dklen=len(expected)
        )
        return hmac.compare_digest(candidate, expected)
    except Exception:
        return False


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    pad = "=" * ((4 - len(data) % 4) % 4)
    return base64.urlsafe_b64decode(data + pad)


def create_access_token(user_id: int, email: str, ttl_seconds: int = TOKEN_TTL_SECONDS) -> str:
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": str(user_id),
        "email": email,
        "iat": now,
        "exp": now + ttl_seconds,
    }
    signing_input = (
        f"{_b64url_encode(json.dumps(header, separators=(',', ':')).encode('utf-8'))}."
        f"{_b64url_encode(json.dumps(payload, separators=(',', ':')).encode('utf-8'))}"
    )
    sig = hmac.new(_get_jwt_secret(), signing_input.encode("ascii"), hashlib.sha256).digest()
    return f"{signing_input}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> dict[str, Any]:
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Malformed token.")
    header_b64, payload_b64, sig_b64 = parts
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(_get_jwt_secret(), signing_input, hashlib.sha256).digest()
    try:
        actual_sig = _b64url_decode(sig_b64)
    except Exception as exc:
        raise ValueError("Invalid token signature encoding.") from exc
    if not hmac.compare_digest(expected_sig, actual_sig):
        raise ValueError("Invalid token signature.")

    header = json.loads(_b64url_decode(header_b64).decode("utf-8"))
    if header.get("alg") != "HS256":
        raise ValueError("Unsupported JWT algorithm.")
    payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    if int(payload.get("exp", 0)) < int(time.time()):
        raise ValueError("Token expired.")
    return payload


def set_session_cookie(response: Response, token: str) -> None:
    default_secure = "true" if _is_production() else "false"
    secure = os.getenv("COOKIE_SECURE", default_secure).strip().lower() == "true"
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=TOKEN_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=secure,
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")


def _extract_token(request: Request) -> tuple[str | None, bool]:
    """Return (token, came_from_cookie)."""
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip(), False
    cookie_tok = request.cookies.get(SESSION_COOKIE_NAME)
    if cookie_tok:
        return cookie_tok, True
    return None, False


def _verify_csrf_origin(request: Request, allowed_origins: list[str]) -> None:
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    origin = request.headers.get("Origin")
    if not origin:
        return
    normalized = origin.rstrip("/")
    allowed = {o.rstrip("/") for o in allowed_origins if o.strip()}
    # Also permit same-host requests proxied by Next.js runtime route handler.
    host_origin = f"{request.url.scheme}://{request.url.netloc}".rstrip("/")
    allowed.add(host_origin)
    if normalized not in allowed:
        raise HTTPException(status_code=403, detail="Origin not permitted for cookie-auth request.")


def get_current_user(request: Request) -> dict[str, Any]:
    token, from_cookie = _extract_token(request)
    if not token:
        raise HTTPException(status_code=401, detail="Authentication required.")
    if from_cookie:
        allowed_origins = os.getenv(
            "CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
        ).split(",")
        _verify_csrf_origin(request, allowed_origins)
    try:
        payload = decode_access_token(token)
        uid = int(payload["sub"])
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired session.") from exc
    user = get_user_by_id(uid)
    if not user:
        raise HTTPException(status_code=401, detail="User account no longer exists.")
    return user
