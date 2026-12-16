"""Secret-safe Gmail SMTP authentication diagnostic script for CareerPilot.

Tests configuration loading, environment overrides, password shape checks (without
exposing the password), and SMTP AUTH only (sends NO emails).
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import smtplib
import socket
import ssl
import sys

from dotenv import dotenv_values

# Ensure backend/ is on sys.path regardless of working directory
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Capture pre-import OS environment variables to detect overrides
PRE_EXISTING_ENV = {
    k: os.environ.get(k)
    for k in ("SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD", "SMTP_FROM_EMAIL")
    if k in os.environ
}

from app.core.config import ENV_FILE_PATH, settings  # noqa: E402


def _mask_email(addr: str | None) -> str:
    if not addr or "@" not in addr:
        return "<unset>"
    local, domain = addr.split("@", 1)
    if len(local) <= 2:
        masked_local = local[0] + "*" * max(len(local) - 1, 1)
    else:
        masked_local = f"{local[:2]}***{local[-1]}"
    return f"{masked_local}@{domain}"


def _sha256_short(val: str | None) -> str:
    if not val:
        return "<empty>"
    return hashlib.sha256(val.encode("utf-8")).hexdigest()[:12]


def inspect_environment() -> None:
    print("=== 1. Paths & Config Discovery ===")
    print("cwd:", Path.cwd().resolve())
    print("backend_dir:", BACKEND_DIR)
    print("env_file_path:", ENV_FILE_PATH.resolve(), "exists:", ENV_FILE_PATH.exists())
    print("settings_env_file:", settings.model_config.get("env_file"))

    other_envs = [
        str(p.resolve())
        for p in BACKEND_DIR.parent.rglob(".env*")
        if "venv" not in p.parts and "node_modules" not in p.parts and ".git" not in p.parts
    ]
    print("workspace_env_files:", other_envs)

    dotenv_map = dotenv_values(ENV_FILE_PATH) if ENV_FILE_PATH.exists() else {}
    file_user = dotenv_map.get("SMTP_USER")
    file_pass = dotenv_map.get("SMTP_PASSWORD")
    file_from = dotenv_map.get("SMTP_FROM_EMAIL")

    print("\n=== 2. Loaded SMTP Configuration (Masked) ===")
    print("SMTP_HOST:", settings.SMTP_HOST)
    print("SMTP_PORT:", settings.SMTP_PORT)
    print("SMTP_USE_TLS:", settings.SMTP_USE_TLS, "SMTP_USE_SSL:", settings.SMTP_USE_SSL)
    print("SMTP_USER (masked):", _mask_email(settings.SMTP_USER))
    print("SMTP_FROM_EMAIL (masked):", _mask_email(settings.SMTP_FROM_EMAIL))
    print("SMTP_USER == SMTP_FROM_EMAIL:", (settings.SMTP_USER or "").strip().lower() == (settings.SMTP_FROM_EMAIL or "").strip().lower())
    print("pre_existing_os_env_overrides:", list(PRE_EXISTING_ENV.keys()))
    print("SMTP_USER matches .env:", _sha256_short(settings.SMTP_USER) == _sha256_short(file_user))
    print("SMTP_PASSWORD matches .env:", _sha256_short(settings.SMTP_PASSWORD) == _sha256_short(file_pass))
    print("SMTP_FROM_EMAIL matches .env:", _sha256_short(settings.SMTP_FROM_EMAIL) == _sha256_short(file_from))

    pw = settings.SMTP_PASSWORD or ""
    print("\n=== 3. Password Shape Diagnostics (No Secret Printed) ===")
    print("length:", len(pw))
    print("has_leading_or_trailing_whitespace:", pw != pw.strip())
    print("has_any_whitespace:", any(c.isspace() for c in pw))
    print("is_ascii_printable:", all(c.isascii() and c.isprintable() for c in pw))
    print("all_lowercase_letters (expected for Google App Password):", pw.isascii() and pw.isalpha() and pw.islower())
    print("contains_uppercase:", any(c.isupper() for c in pw))
    print("contains_digits:", any(c.isdigit() for c in pw))
    print("contains_symbols:", any(not c.isalnum() for c in pw))


def test_smtp_auth_only() -> int:
    print("\n=== 4. Gmail SMTP Authentication-Only Check (No Email Sent) ===")
    if not settings.SMTP_HOST or not settings.SMTP_USER or not settings.SMTP_PASSWORD:
        print("RESULT: MISSING_CREDENTIALS")
        return 2

    host = settings.SMTP_HOST
    port = settings.SMTP_PORT
    try:
        ipv4 = socket.gethostbyname(host)
        print("resolved_ipv4:", ipv4)
    except OSError as exc:
        print("dns_resolution_error:", exc.__class__.__name__)
        return 3

    import base64
    try:
        with smtplib.SMTP(timeout=15) as server:
            server.connect(ipv4, port)
            server._host = host
            code_ehlo1, _ = server.ehlo()
            print("ehlo_initial:", code_ehlo1)
            if settings.SMTP_USE_TLS and not settings.SMTP_USE_SSL:
                code_tls, _ = server.starttls(context=ssl.create_default_context())
                print("starttls:", code_tls)
                code_ehlo2, _ = server.ehlo()
                print("ehlo_post_tls:", code_ehlo2)

            # Use explicit AUTH LOGIN step so Gmail returns full 534/535 diagnostic code
            c_auth, _ = server.docmd("AUTH", "LOGIN")
            if c_auth != 334:
                print("RESULT: AUTH_CHALLENGE_FAILED", c_auth)
                return 1
            c_user, _ = server.docmd(base64.b64encode(settings.SMTP_USER.encode("utf-8")).decode("ascii"))
            if c_user != 334:
                print("RESULT: USERNAME_REJECTED", c_user)
                return 1
            c_pass, resp_pass = server.docmd(base64.b64encode(settings.SMTP_PASSWORD.encode("utf-8")).decode("ascii"))
            if c_pass == 235:
                print("RESULT: AUTH_SUCCESS (235)")
                return 0
            msg = resp_pass.decode(errors="ignore") if isinstance(resp_pass, bytes) else str(resp_pass)
            print("RESULT: AUTH_REJECTED", "smtp_code:", c_pass, "message:", msg.strip())
            return 1
    except Exception as exc:
        print("RESULT: SMTP_ERROR", exc.__class__.__name__, repr(exc))
        return 1


if __name__ == "__main__":
    inspect_environment()
    sys.exit(test_smtp_auth_only())
