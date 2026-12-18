"""Shared authorization, student isolation, and database lookup guards for CareerPilot agent tools."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.agents.gemini_engine import GeminiExecutionContext
from app.core.rbac import has_permission
from app.models.user import User


def resolve_authenticated_user(db: Session, context: GeminiExecutionContext) -> User:
    """Load and validate the authenticated, active user bound to this execution context."""
    user = db.get(User, context.user_id)
    if not user:
        raise LookupError(f"Authenticated user (id={context.user_id}) was not found.")
    if not user.is_active:
        raise PermissionError("User account is deactivated.")
    if user.role != context.role:
        raise PermissionError("Execution context role does not match database user role.")
    return user


def assert_same_student(
    context: GeminiExecutionContext,
    target_user_id: int | None,
) -> int:
    """Prevent horizontal privilege escalation across students."""
    if target_user_id is not None and int(target_user_id) != int(context.user_id):
        raise PermissionError("Cross-student data access is prohibited.")
    return int(context.user_id)


def assert_admin_permission(
    db: Session,
    context: GeminiExecutionContext,
    permission: str,
) -> User:
    """Verify the caller is an active administrator holding the required RBAC permission."""
    user = resolve_authenticated_user(db, context)
    if user.role != "admin" or not has_permission(user, permission):
        raise PermissionError(f"Administrator permission '{permission}' is required.")
    return user
