"""Authentication and role-based authorization FastAPI dependencies."""
from __future__ import annotations

from fastapi import Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.database import SessionLocal, get_db
from app.core.rbac import has_permission
from app.core.security import decode_token_payload
from app.models.revoked_token import RevokedToken
from app.models.user import User
from app.services.audit_service import record_admin_audit

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/student/login")


def get_current_token_payload(token: str = Depends(oauth2_scheme)) -> dict:
    payload = decode_token_payload(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return payload


def get_current_user(
    payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> User:
    jti = payload.get("jti")
    if jti and db.query(RevokedToken).filter(RevokedToken.jti == jti).first():
        raise HTTPException(status_code=401, detail="Token has been revoked")

    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid authentication subject")

    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="User account is deactivated")
    return user


def require_student(user: User = Depends(get_current_user)) -> User:
    if user.role != "student":
        raise HTTPException(status_code=403, detail="Student access required")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access required")
    return user


def require_permission(permission: str):
    """Enforce granular RBAC permission on administrator endpoints and log denied attempts."""

    def _dependency(
        request: Request,
        user: User = Depends(require_admin),
    ) -> User:
        if not has_permission(user, permission):
            with SessionLocal() as audit_db:
                try:
                    record_admin_audit(
                        audit_db,
                        actor=user,
                        action=f"permission.denied:{permission}",
                        target_type="endpoint",
                        target_id=request.url.path[:80],
                        status="denied",
                        metadata={"method": request.method, "required_permission": permission},
                    )
                    audit_db.commit()
                except Exception:
                    audit_db.rollback()
            raise HTTPException(
                status_code=403,
                detail=f"Administrator permission '{permission}' is required.",
            )
        return user

    return _dependency
