"""Append-only administrative audit trail helper."""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from app.core.rbac import normalize_admin_role
from app.models.admin_audit import AdminAuditLog
from app.models.user import User

_BLOCKED_KEYS = ("password", "token", "secret", "api_key", "hash", "authorization")


def sanitize_audit_metadata(raw: dict[str, Any] | None) -> dict[str, Any]:
    """Strip any potential credentials, tokens, or secrets before storing audit metadata."""
    if not raw:
        return {}
    clean: dict[str, Any] = {}
    for k, v in raw.items():
        key_str = str(k)
        if any(bad in key_str.lower() for bad in _BLOCKED_KEYS):
            continue
        if isinstance(v, str):
            clean[key_str] = v[:400]
        elif isinstance(v, (int, float, bool)) or v is None:
            clean[key_str] = v
        elif isinstance(v, list):
            clean[key_str] = [str(x)[:100] for x in v[:20]]
        else:
            clean[key_str] = str(v)[:300]
    return clean


def record_admin_audit(
    db: Session,
    *,
    actor: User,
    action: str,
    target_type: str,
    target_id: int | str | None = None,
    status: str = "success",
    metadata: dict[str, Any] | None = None,
) -> AdminAuditLog:
    """Append an audit log row in the caller's transaction so commits are atomic with the action."""
    entry = AdminAuditLog(
        actor_id=actor.id,
        actor_email=actor.email,
        actor_admin_role=normalize_admin_role(actor) or actor.role,
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else None,
        status=status,
        metadata_json=json.dumps(sanitize_audit_metadata(metadata)),
    )
    db.add(entry)
    return entry
