"""Granular Role-Based Access Control (RBAC) for CareerPilot administrators."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.user import User

ADMIN_ROLES: tuple[str, ...] = (
    "super_admin",
    "content_manager",
    "assessment_manager",
    "support_manager",
    "analytics_viewer",
)

ADMIN_ROLE_LABELS: dict[str, str] = {
    "super_admin": "Super Admin",
    "content_manager": "Content Manager",
    "assessment_manager": "Assessment Manager",
    "support_manager": "Support Manager",
    "analytics_viewer": "Analytics Viewer",
}

ADMIN_ROLE_DESCRIPTIONS: dict[str, str] = {
    "super_admin": "Full platform control including student management, content, assessments, support, audit logs, and RBAC.",
    "content_manager": "Manage careers, skills, learning resources, verification, branch mappings, and exam catalogs.",
    "assessment_manager": "Manage written assessments, coding IDE questions/test cases, quiz banks, and assessment analytics.",
    "support_manager": "Manage student support tickets, homepage contact inquiries, status updates, and internal notes.",
    "analytics_viewer": "Read-only access to dashboard statistics, reports, AI telemetry, and system health.",
}

ADMIN_ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "super_admin": frozenset(
        {
            "students:read",
            "students:write",
            "content:read",
            "content:write",
            "assessments:read",
            "assessments:write",
            "support:read",
            "support:write",
            "analytics:read",
            "audit:read",
            "admin:manage",
        }
    ),
    "content_manager": frozenset(
        {
            "content:read",
            "content:write",
            "analytics:read",
        }
    ),
    "assessment_manager": frozenset(
        {
            "assessments:read",
            "assessments:write",
            "analytics:read",
        }
    ),
    "support_manager": frozenset(
        {
            "support:read",
            "support:write",
            "students:support_view",
        }
    ),
    "analytics_viewer": frozenset(
        {
            "analytics:read",
        }
    ),
}


def normalize_admin_role(user: "User | None") -> str | None:
    if not user or getattr(user, "role", None) != "admin":
        return None
    raw = (getattr(user, "admin_role", None) or "super_admin").strip().lower()
    return raw if raw in ADMIN_ROLE_PERMISSIONS else "super_admin"


def get_user_permissions(user: "User | None") -> list[str]:
    admin_role = normalize_admin_role(user)
    if not admin_role:
        return []
    return sorted(ADMIN_ROLE_PERMISSIONS[admin_role])


def has_permission(user: "User | None", permission: str) -> bool:
    admin_role = normalize_admin_role(user)
    if not admin_role:
        return False
    return permission in ADMIN_ROLE_PERMISSIONS[admin_role]
