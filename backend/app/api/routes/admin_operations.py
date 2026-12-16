"""Admin Operations API: Support Inbox, Resource Verification, Catalogs CRUD, AI/System Health, Audit Logs, and RBAC."""
from __future__ import annotations

from datetime import datetime, time, timezone
import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.agents.llm_client import is_llm_configured
from app.agents.student_context import ensure_catalog_seeded, safe_json_loads
from app.api.deps import require_admin, require_permission
from app.core.config import settings
from app.core.database import check_database_health, get_db
from app.core.rbac import (
    ADMIN_ROLES,
    ADMIN_ROLE_DESCRIPTIONS,
    ADMIN_ROLE_LABELS,
    ADMIN_ROLE_PERMISSIONS,
    get_user_permissions,
    normalize_admin_role,
)
from app.models.admin_audit import AdminAuditLog
from app.models.career_recommendation import AcademicBranch, BranchCareerMapping, JobRoleSkill
from app.models.contact import ContactInquiry
from app.models.module2 import AgentExecutionLog, ExamCatalog, JobRole, Quiz, QuizQuestion
from app.models.resource import LearningResource
from app.models.settings_support import SupportTicket
from app.models.skill import Skill
from app.models.user import User
from app.schemas.admin import (
    AdminAuditLogOut,
    AdminBranchIn,
    AdminBranchMappingIn,
    AdminBranchStatusIn,
    AdminExamIn,
    AdminQuizQuestionIn,
    AdminResourceIn,
    AdminResourceVerifyIn,
    AdminRoleAssignIn,
    AdminRoleSkillIn,
    AdminStatusUpdateIn,
    AdminSupportItemOut,
    AdminSupportUpdateIn,
)
from app.services.audit_service import record_admin_audit
from app.services.code_executor import get_engine_capabilities
from app.services.email_service import is_smtp_configured

router = APIRouter(tags=["Admin Operations"])


def _parse_date_bounds(date_from: str | None, date_to: str | None) -> tuple[datetime | None, datetime | None]:
    start_dt: datetime | None = None
    end_dt: datetime | None = None
    if date_from and date_from.strip():
        try:
            d = datetime.strptime(date_from.strip(), "%Y-%m-%d").date()
            start_dt = datetime.combine(d, time.min, tzinfo=timezone.utc)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="date_from must use YYYY-MM-DD format") from exc
    if date_to and date_to.strip():
        try:
            d = datetime.strptime(date_to.strip(), "%Y-%m-%d").date()
            end_dt = datetime.combine(d, time.max, tzinfo=timezone.utc)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="date_to must use YYYY-MM-DD format") from exc
    return start_dt, end_dt


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _serialize_support_ticket(ticket: SupportTicket) -> AdminSupportItemOut:
    requester = ticket.user
    assignee = ticket.assigned_to
    return AdminSupportItemOut(
        id=ticket.id,
        source="support_ticket",
        user_id=ticket.user_id,
        requester_name=requester.full_name if requester else f"Student #{ticket.user_id}",
        requester_email=requester.email if requester else "",
        category=ticket.category,
        subject=ticket.subject,
        description=ticket.description,
        attachment_name=ticket.attachment_name,
        status=ticket.status or "open",
        assigned_to_id=ticket.assigned_to_id,
        assigned_to_name=assignee.full_name if assignee else None,
        admin_notes=ticket.admin_notes,
        created_at=ticket.created_at,
        resolved_at=ticket.resolved_at,
    )


def _serialize_contact_inquiry(inquiry: ContactInquiry) -> AdminSupportItemOut:
    assignee = inquiry.assigned_to
    return AdminSupportItemOut(
        id=inquiry.id,
        source="contact_inquiry",
        user_id=None,
        requester_name=inquiry.full_name,
        requester_email=inquiry.email,
        category="contact_inquiry",
        subject=inquiry.subject,
        description=inquiry.message,
        attachment_name=None,
        status=inquiry.status or "open",
        assigned_to_id=inquiry.assigned_to_id,
        assigned_to_name=assignee.full_name if assignee else None,
        admin_notes=inquiry.admin_notes,
        created_at=inquiry.created_at,
        resolved_at=inquiry.resolved_at,
    )


# ---------------------------------------------------------------------------
# 1. Support & Contact Requests Inbox
# ---------------------------------------------------------------------------
@router.get("/support-requests")
def list_support_requests(
    search: str | None = Query(default=None),
    category: str | None = Query(default=None),
    status: str | None = Query(default=None),
    source: str | None = Query(default=None),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("support:read")),
):
    start_dt, end_dt = _parse_date_bounds(date_from, date_to)
    items: list[AdminSupportItemOut] = []

    if source in (None, "", "support_ticket"):
        tickets = (
            db.query(SupportTicket)
            .options(joinedload(SupportTicket.user), joinedload(SupportTicket.assigned_to))
            .order_by(SupportTicket.id.desc())
            .all()
        )
        items.extend(_serialize_support_ticket(t) for t in tickets)

    if source in (None, "", "contact_inquiry"):
        inquiries = (
            db.query(ContactInquiry)
            .options(joinedload(ContactInquiry.assigned_to))
            .order_by(ContactInquiry.id.desc())
            .all()
        )
        items.extend(_serialize_contact_inquiry(inq) for inq in inquiries)

    summary = {"total": len(items), "open": 0, "in_progress": 0, "resolved": 0, "closed": 0}
    for row in items:
        if row.status in summary:
            summary[row.status] += 1

    filtered: list[AdminSupportItemOut] = []
    term = search.strip().lower() if search and search.strip() else ""
    cat_filter = category.strip().lower() if category and category.strip() else ""
    status_filter = status.strip().lower() if status and status.strip() else ""

    for row in items:
        if cat_filter and row.category.lower() != cat_filter:
            continue
        if status_filter and row.status.lower() != status_filter:
            continue
        created_utc = _as_utc(row.created_at)
        if start_dt and created_utc and created_utc < start_dt:
            continue
        if end_dt and created_utc and created_utc > end_dt:
            continue
        if term:
            id_tokens = {str(row.id), f"#{row.id}", f"st-{row.id}", f"ci-{row.id}"}
            haystack = " ".join(
                [
                    row.requester_name.lower(),
                    row.requester_email.lower(),
                    row.subject.lower(),
                    row.description.lower(),
                    row.category.lower(),
                ]
            )
            if term not in haystack and term not in id_tokens:
                continue
        filtered.append(row)

    filtered.sort(
        key=lambda x: (_as_utc(x.created_at) or datetime.min.replace(tzinfo=timezone.utc), x.id),
        reverse=True,
    )

    admins = (
        db.query(User)
        .filter(User.role == "admin", User.is_active.is_(True))
        .order_by(User.full_name.asc())
        .all()
    )
    assignees = [
        {
            "id": a.id,
            "full_name": a.full_name,
            "email": a.email,
            "admin_role": normalize_admin_role(a),
        }
        for a in admins
    ]
    return {"items": filtered, "summary": summary, "assignees": assignees}


@router.patch("/support-requests/{source}/{item_id}", response_model=AdminSupportItemOut)
def update_support_request(
    source: str,
    item_id: int,
    payload: AdminSupportUpdateIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("support:write")),
):
    if source not in {"support_ticket", "contact_inquiry"}:
        raise HTTPException(status_code=404, detail="Unsupported request source")

    target: SupportTicket | ContactInquiry | None
    if source == "support_ticket":
        target = db.get(SupportTicket, item_id)
    else:
        target = db.get(ContactInquiry, item_id)

    if not target:
        raise HTTPException(status_code=404, detail="Support or contact request not found")

    if payload.clear_assignee:
        target.assigned_to_id = None
    elif payload.assigned_to_id is not None:
        assignee = (
            db.query(User)
            .filter(User.id == payload.assigned_to_id, User.role == "admin", User.is_active.is_(True))
            .first()
        )
        if not assignee:
            raise HTTPException(status_code=400, detail="Assigned user must be an active administrator")
        target.assigned_to_id = assignee.id

    if payload.status is not None:
        target.status = payload.status
        if payload.status in {"resolved", "closed"}:
            if target.resolved_at is None:
                target.resolved_at = datetime.now(timezone.utc)
        else:
            target.resolved_at = None

    if payload.admin_notes is not None:
        target.admin_notes = payload.admin_notes.strip() or None

    record_admin_audit(
        db,
        actor=actor,
        action="update_support_request",
        target_type=source,
        target_id=item_id,
        metadata={
            "status": target.status,
            "assigned_to_id": target.assigned_to_id,
            "has_notes": bool(target.admin_notes),
        },
    )
    db.commit()
    db.refresh(target)

    if source == "support_ticket":
        refreshed = (
            db.query(SupportTicket)
            .options(joinedload(SupportTicket.user), joinedload(SupportTicket.assigned_to))
            .filter(SupportTicket.id == item_id)
            .first()
        )
        return _serialize_support_ticket(refreshed or target)

    refreshed_inq = (
        db.query(ContactInquiry)
        .options(joinedload(ContactInquiry.assigned_to))
        .filter(ContactInquiry.id == item_id)
        .first()
    )
    return _serialize_contact_inquiry(refreshed_inq or target)


# ---------------------------------------------------------------------------
# 2. Learning Resource Verification Manager
# ---------------------------------------------------------------------------
def _serialize_resource(res: LearningResource, skill_map: dict[int, str], user_map: dict[int, str]) -> dict[str, Any]:
    return {
        "id": res.id,
        "title": res.title,
        "url": res.url,
        "description": res.description,
        "resource_type": res.resource_type,
        "skill_id": res.skill_id,
        "skill_name": skill_map.get(res.skill_id) if res.skill_id else None,
        "related_branch": res.related_branch,
        "related_exam": res.related_exam,
        "related_role": res.related_role,
        "topic": res.topic,
        "difficulty": res.difficulty,
        "provider": res.provider,
        "is_verified": bool(res.is_verified),
        "last_verified_at": res.last_verified_at,
        "verified_by_id": res.verified_by_id,
        "verified_by_name": user_map.get(res.verified_by_id) if res.verified_by_id else None,
        "created_at": res.created_at,
    }


@router.get("/resources")
def list_admin_resources(
    search: str | None = Query(default=None),
    branch: str | None = Query(default=None),
    exam: str | None = Query(default=None),
    topic: str | None = Query(default=None),
    resource_type: str | None = Query(default=None),
    verified: bool | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("content:read")),
):
    ensure_catalog_seeded(db)
    query = db.query(LearningResource)
    if branch and branch.strip():
        query = query.filter(LearningResource.related_branch.ilike(branch.strip()))
    if exam and exam.strip():
        query = query.filter(LearningResource.related_exam.ilike(f"%{exam.strip()}%"))
    if topic and topic.strip():
        query = query.filter(LearningResource.topic.ilike(f"%{topic.strip()}%"))
    if resource_type and resource_type.strip():
        query = query.filter(LearningResource.resource_type == resource_type.strip())
    if verified is not None:
        query = query.filter(LearningResource.is_verified.is_(verified))

    rows = query.order_by(LearningResource.id.desc()).all()
    if search and search.strip():
        term = search.strip().lower()
        rows = [
            r
            for r in rows
            if term in (r.title or "").lower()
            or term in (r.url or "").lower()
            or term in (r.topic or "").lower()
            or term in (r.related_role or "").lower()
            or term in (r.related_exam or "").lower()
            or term in (r.provider or "").lower()
        ]

    skill_map = {s.id: s.name for s in db.query(Skill).all()}
    verifier_ids = {r.verified_by_id for r in rows if r.verified_by_id}
    user_map = (
        {u.id: u.full_name for u in db.query(User).filter(User.id.in_(verifier_ids)).all()}
        if verifier_ids
        else {}
    )
    return [_serialize_resource(r, skill_map, user_map) for r in rows]


@router.post("/resources", status_code=201)
def create_admin_resource(
    payload: AdminResourceIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("content:write")),
):
    if payload.skill_id is not None and not db.get(Skill, payload.skill_id):
        raise HTTPException(status_code=404, detail="Referenced skill not found")

    res = LearningResource(
        title=payload.title.strip(),
        url=payload.url,
        description=payload.description.strip() if payload.description else None,
        resource_type=payload.resource_type.strip(),
        skill_id=payload.skill_id,
        related_branch=payload.related_branch.strip().upper() if payload.related_branch else None,
        related_exam=payload.related_exam.strip() if payload.related_exam else None,
        related_role=payload.related_role.strip() if payload.related_role else None,
        topic=payload.topic.strip() if payload.topic else None,
        difficulty=payload.difficulty,
        provider=payload.provider.strip() if payload.provider else None,
        is_verified=False,
    )
    db.add(res)
    db.flush()
    record_admin_audit(
        db,
        actor=actor,
        action="create_resource",
        target_type="learning_resource",
        target_id=res.id,
        metadata={"title": res.title, "branch": res.related_branch},
    )
    db.commit()
    db.refresh(res)
    skill_map = {s.id: s.name for s in db.query(Skill).filter(Skill.id == res.skill_id).all()} if res.skill_id else {}
    return _serialize_resource(res, skill_map, {})


@router.put("/resources/{resource_id}")
def update_admin_resource(
    resource_id: int,
    payload: AdminResourceIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("content:write")),
):
    res = db.get(LearningResource, resource_id)
    if not res:
        raise HTTPException(status_code=404, detail="Learning resource not found")
    if payload.skill_id is not None and not db.get(Skill, payload.skill_id):
        raise HTTPException(status_code=404, detail="Referenced skill not found")

    res.title = payload.title.strip()
    res.url = payload.url
    res.description = payload.description.strip() if payload.description else None
    res.resource_type = payload.resource_type.strip()
    res.skill_id = payload.skill_id
    res.related_branch = payload.related_branch.strip().upper() if payload.related_branch else None
    res.related_exam = payload.related_exam.strip() if payload.related_exam else None
    res.related_role = payload.related_role.strip() if payload.related_role else None
    res.topic = payload.topic.strip() if payload.topic else None
    res.difficulty = payload.difficulty
    res.provider = payload.provider.strip() if payload.provider else None

    record_admin_audit(
        db,
        actor=actor,
        action="update_resource",
        target_type="learning_resource",
        target_id=res.id,
        metadata={"title": res.title},
    )
    db.commit()
    db.refresh(res)
    skill_map = {s.id: s.name for s in db.query(Skill).filter(Skill.id == res.skill_id).all()} if res.skill_id else {}
    user_map = (
        {actor.id: actor.full_name}
        if res.verified_by_id == actor.id
        else ({res.verified_by_id: u.full_name} if res.verified_by_id and (u := db.get(User, res.verified_by_id)) else {})
    )
    return _serialize_resource(res, skill_map, user_map)


@router.patch("/resources/{resource_id}/verify")
def verify_admin_resource(
    resource_id: int,
    payload: AdminResourceVerifyIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("content:write")),
):
    res = db.get(LearningResource, resource_id)
    if not res:
        raise HTTPException(status_code=404, detail="Learning resource not found")

    res.is_verified = payload.is_verified
    if payload.is_verified:
        res.last_verified_at = datetime.now(timezone.utc)
        res.verified_by_id = actor.id
        action_name = "reverify_resource" if payload.reverify else "verify_resource"
    else:
        action_name = "unverify_resource"

    record_admin_audit(
        db,
        actor=actor,
        action=action_name,
        target_type="learning_resource",
        target_id=res.id,
        metadata={"title": res.title, "is_verified": res.is_verified},
    )
    db.commit()
    db.refresh(res)
    skill_map = {s.id: s.name for s in db.query(Skill).filter(Skill.id == res.skill_id).all()} if res.skill_id else {}
    verifier_name = u.full_name if res.verified_by_id and (u := db.get(User, res.verified_by_id)) else None
    user_map = {res.verified_by_id: verifier_name} if res.verified_by_id and verifier_name else {}
    return _serialize_resource(res, skill_map, user_map)


@router.delete("/resources/{resource_id}")
def delete_admin_resource(
    resource_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("content:write")),
):
    res = db.get(LearningResource, resource_id)
    if not res:
        raise HTTPException(status_code=404, detail="Learning resource not found")
    title = res.title
    db.delete(res)
    record_admin_audit(
        db,
        actor=actor,
        action="delete_resource",
        target_type="learning_resource",
        target_id=resource_id,
        metadata={"title": title},
    )
    db.commit()
    return {"message": "Learning resource deleted"}


# ---------------------------------------------------------------------------
# 3. Academic Branches, Branch-to-Career Mappings, Role Skills, Exams & Quiz Bank
# ---------------------------------------------------------------------------
@router.get("/branches")
def list_admin_branches(
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("content:read")),
):
    ensure_catalog_seeded(db)
    branches = db.query(AcademicBranch).order_by(AcademicBranch.id.asc()).all()
    counts = dict(
        db.query(BranchCareerMapping.branch_id, func.count(BranchCareerMapping.id))
        .group_by(BranchCareerMapping.branch_id)
        .all()
    )
    return [
        {
            "id": b.id,
            "code": b.code,
            "name": b.name,
            "description": b.description,
            "is_active": bool(b.is_active),
            "mapped_roles_count": int(counts.get(b.id, 0)),
        }
        for b in branches
    ]


@router.post("/branches", status_code=201)
def create_admin_branch(
    payload: AdminBranchIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("content:write")),
):
    code = payload.code.strip().upper()
    if db.query(AcademicBranch).filter(func.upper(AcademicBranch.code) == code).first():
        raise HTTPException(status_code=409, detail="Academic branch code already exists")
    branch = AcademicBranch(
        code=code,
        name=payload.name.strip(),
        description=payload.description.strip() if payload.description else None,
        is_active=payload.is_active,
    )
    db.add(branch)
    db.flush()
    record_admin_audit(
        db,
        actor=actor,
        action="create_branch",
        target_type="academic_branch",
        target_id=branch.id,
        metadata={"code": branch.code, "name": branch.name},
    )
    db.commit()
    db.refresh(branch)
    return {
        "id": branch.id,
        "code": branch.code,
        "name": branch.name,
        "description": branch.description,
        "is_active": bool(branch.is_active),
        "mapped_roles_count": 0,
    }


@router.put("/branches/{branch_id}")
def update_admin_branch(
    branch_id: int,
    payload: AdminBranchIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("content:write")),
):
    branch = db.get(AcademicBranch, branch_id)
    if not branch:
        raise HTTPException(status_code=404, detail="Academic branch not found")
    code = payload.code.strip().upper()
    clash = (
        db.query(AcademicBranch)
        .filter(func.upper(AcademicBranch.code) == code, AcademicBranch.id != branch_id)
        .first()
    )
    if clash:
        raise HTTPException(status_code=409, detail="Another branch already uses this code")

    branch.code = code
    branch.name = payload.name.strip()
    branch.description = payload.description.strip() if payload.description else None
    branch.is_active = payload.is_active
    record_admin_audit(
        db,
        actor=actor,
        action="update_branch",
        target_type="academic_branch",
        target_id=branch.id,
        metadata={"code": branch.code, "is_active": branch.is_active},
    )
    db.commit()
    db.refresh(branch)
    count = db.query(BranchCareerMapping).filter(BranchCareerMapping.branch_id == branch.id).count()
    return {
        "id": branch.id,
        "code": branch.code,
        "name": branch.name,
        "description": branch.description,
        "is_active": bool(branch.is_active),
        "mapped_roles_count": count,
    }


@router.patch("/branches/{branch_id}/status")
def toggle_admin_branch_status(
    branch_id: int,
    payload: AdminBranchStatusIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("content:write")),
):
    branch = db.get(AcademicBranch, branch_id)
    if not branch:
        raise HTTPException(status_code=404, detail="Academic branch not found")
    branch.is_active = payload.is_active
    record_admin_audit(
        db,
        actor=actor,
        action="toggle_branch_status",
        target_type="academic_branch",
        target_id=branch.id,
        metadata={"code": branch.code, "is_active": branch.is_active},
    )
    db.commit()
    db.refresh(branch)
    return {"id": branch.id, "code": branch.code, "is_active": bool(branch.is_active)}


@router.get("/branch-mappings")
def list_branch_mappings(
    branch_id: int | None = Query(default=None),
    job_role_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("content:read")),
):
    ensure_catalog_seeded(db)
    query = db.query(BranchCareerMapping).options(
        joinedload(BranchCareerMapping.branch),
        joinedload(BranchCareerMapping.job_role),
    )
    if branch_id is not None:
        query = query.filter(BranchCareerMapping.branch_id == branch_id)
    if job_role_id is not None:
        query = query.filter(BranchCareerMapping.job_role_id == job_role_id)

    mappings = query.order_by(BranchCareerMapping.branch_id.asc(), BranchCareerMapping.relevance_weight.desc()).all()
    roles = db.query(JobRole).order_by(JobRole.title.asc()).all()
    return {
        "items": [
            {
                "id": m.id,
                "branch_id": m.branch_id,
                "branch_code": m.branch.code if m.branch else "",
                "branch_name": m.branch.name if m.branch else "",
                "job_role_id": m.job_role_id,
                "job_role_title": m.job_role.title if m.job_role else "",
                "job_role_category": m.job_role.category if m.job_role else "",
                "relevance_weight": m.relevance_weight,
                "rationale": m.rationale,
            }
            for m in mappings
        ],
        "job_roles": [{"id": r.id, "title": r.title, "category": r.category} for r in roles],
    }


@router.post("/branch-mappings", status_code=201)
def create_branch_mapping(
    payload: AdminBranchMappingIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("content:write")),
):
    branch = db.get(AcademicBranch, payload.branch_id)
    role = db.get(JobRole, payload.job_role_id)
    if not branch or not role:
        raise HTTPException(status_code=404, detail="Branch or job role not found")
    existing = (
        db.query(BranchCareerMapping)
        .filter(
            BranchCareerMapping.branch_id == payload.branch_id,
            BranchCareerMapping.job_role_id == payload.job_role_id,
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="This branch-to-career mapping already exists")

    mapping = BranchCareerMapping(
        branch_id=payload.branch_id,
        job_role_id=payload.job_role_id,
        relevance_weight=payload.relevance_weight,
        rationale=payload.rationale.strip() if payload.rationale else None,
    )
    db.add(mapping)
    db.flush()
    record_admin_audit(
        db,
        actor=actor,
        action="create_branch_mapping",
        target_type="branch_career_mapping",
        target_id=mapping.id,
        metadata={"branch": branch.code, "job_role": role.title, "weight": mapping.relevance_weight},
    )
    db.commit()
    return {
        "id": mapping.id,
        "branch_id": mapping.branch_id,
        "branch_code": branch.code,
        "branch_name": branch.name,
        "job_role_id": mapping.job_role_id,
        "job_role_title": role.title,
        "job_role_category": role.category,
        "relevance_weight": mapping.relevance_weight,
        "rationale": mapping.rationale,
    }


@router.put("/branch-mappings/{mapping_id}")
def update_branch_mapping(
    mapping_id: int,
    payload: AdminBranchMappingIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("content:write")),
):
    mapping = db.get(BranchCareerMapping, mapping_id)
    if not mapping:
        raise HTTPException(status_code=404, detail="Mapping not found")
    branch = db.get(AcademicBranch, payload.branch_id)
    role = db.get(JobRole, payload.job_role_id)
    if not branch or not role:
        raise HTTPException(status_code=404, detail="Branch or job role not found")

    clash = (
        db.query(BranchCareerMapping)
        .filter(
            BranchCareerMapping.branch_id == payload.branch_id,
            BranchCareerMapping.job_role_id == payload.job_role_id,
            BranchCareerMapping.id != mapping_id,
        )
        .first()
    )
    if clash:
        raise HTTPException(status_code=409, detail="Mapping for that branch and job role already exists")

    mapping.branch_id = payload.branch_id
    mapping.job_role_id = payload.job_role_id
    mapping.relevance_weight = payload.relevance_weight
    mapping.rationale = payload.rationale.strip() if payload.rationale else None
    record_admin_audit(
        db,
        actor=actor,
        action="update_branch_mapping",
        target_type="branch_career_mapping",
        target_id=mapping.id,
        metadata={"branch": branch.code, "job_role": role.title},
    )
    db.commit()
    return {
        "id": mapping.id,
        "branch_id": mapping.branch_id,
        "branch_code": branch.code,
        "branch_name": branch.name,
        "job_role_id": mapping.job_role_id,
        "job_role_title": role.title,
        "job_role_category": role.category,
        "relevance_weight": mapping.relevance_weight,
        "rationale": mapping.rationale,
    }


@router.delete("/branch-mappings/{mapping_id}")
def delete_branch_mapping(
    mapping_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("content:write")),
):
    mapping = db.get(BranchCareerMapping, mapping_id)
    if not mapping:
        raise HTTPException(status_code=404, detail="Mapping not found")
    db.delete(mapping)
    record_admin_audit(
        db,
        actor=actor,
        action="delete_branch_mapping",
        target_type="branch_career_mapping",
        target_id=mapping_id,
    )
    db.commit()
    return {"message": "Branch mapping deleted"}


@router.get("/role-skills")
def list_role_skills(
    job_role_id: int | None = Query(default=None),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("content:read")),
):
    ensure_catalog_seeded(db)
    query = db.query(JobRoleSkill).options(joinedload(JobRoleSkill.job_role))
    if job_role_id is not None:
        query = query.filter(JobRoleSkill.job_role_id == job_role_id)
    rows = query.order_by(JobRoleSkill.job_role_id.asc(), JobRoleSkill.learning_order.asc()).all()
    if search and search.strip():
        term = search.strip().lower()
        rows = [
            r
            for r in rows
            if term in r.skill_name.lower()
            or term in r.skill_group.lower()
            or (r.job_role and term in r.job_role.title.lower())
        ]
    roles = db.query(JobRole).order_by(JobRole.title.asc()).all()
    return {
        "items": [
            {
                "id": rs.id,
                "job_role_id": rs.job_role_id,
                "job_role_title": rs.job_role.title if rs.job_role else "",
                "skill_name": rs.skill_name,
                "skill_group": rs.skill_group,
                "required_level": rs.required_level,
                "importance": rs.importance,
                "is_optional": bool(rs.is_optional),
                "learning_order": rs.learning_order,
            }
            for rs in rows
        ],
        "job_roles": [{"id": r.id, "title": r.title, "category": r.category} for r in roles],
    }


@router.post("/role-skills", status_code=201)
def create_role_skill(
    payload: AdminRoleSkillIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("content:write")),
):
    role = db.get(JobRole, payload.job_role_id)
    if not role:
        raise HTTPException(status_code=404, detail="Job role not found")
    skill_name = payload.skill_name.strip()
    existing = (
        db.query(JobRoleSkill)
        .filter(
            JobRoleSkill.job_role_id == payload.job_role_id,
            func.lower(JobRoleSkill.skill_name) == skill_name.lower(),
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="Skill already exists on this job role")

    linked_skill = db.query(Skill).filter(func.lower(Skill.name) == skill_name.lower()).first()
    rs = JobRoleSkill(
        job_role_id=payload.job_role_id,
        skill_id=linked_skill.id if linked_skill else None,
        skill_name=skill_name,
        skill_group=payload.skill_group.strip(),
        required_level=payload.required_level,
        importance=payload.importance,
        is_optional=payload.is_optional,
        learning_order=payload.learning_order,
    )
    db.add(rs)
    db.flush()
    record_admin_audit(
        db,
        actor=actor,
        action="create_role_skill",
        target_type="job_role_skill",
        target_id=rs.id,
        metadata={"job_role": role.title, "skill_name": rs.skill_name},
    )
    db.commit()
    return {
        "id": rs.id,
        "job_role_id": rs.job_role_id,
        "job_role_title": role.title,
        "skill_name": rs.skill_name,
        "skill_group": rs.skill_group,
        "required_level": rs.required_level,
        "importance": rs.importance,
        "is_optional": bool(rs.is_optional),
        "learning_order": rs.learning_order,
    }


@router.put("/role-skills/{role_skill_id}")
def update_role_skill(
    role_skill_id: int,
    payload: AdminRoleSkillIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("content:write")),
):
    rs = db.get(JobRoleSkill, role_skill_id)
    if not rs:
        raise HTTPException(status_code=404, detail="Role skill not found")
    role = db.get(JobRole, payload.job_role_id)
    if not role:
        raise HTTPException(status_code=404, detail="Job role not found")

    skill_name = payload.skill_name.strip()
    clash = (
        db.query(JobRoleSkill)
        .filter(
            JobRoleSkill.job_role_id == payload.job_role_id,
            func.lower(JobRoleSkill.skill_name) == skill_name.lower(),
            JobRoleSkill.id != role_skill_id,
        )
        .first()
    )
    if clash:
        raise HTTPException(status_code=409, detail="Another entry with this skill already exists on this job role")

    linked_skill = db.query(Skill).filter(func.lower(Skill.name) == skill_name.lower()).first()
    rs.job_role_id = payload.job_role_id
    rs.skill_id = linked_skill.id if linked_skill else None
    rs.skill_name = skill_name
    rs.skill_group = payload.skill_group.strip()
    rs.required_level = payload.required_level
    rs.importance = payload.importance
    rs.is_optional = payload.is_optional
    rs.learning_order = payload.learning_order

    record_admin_audit(
        db,
        actor=actor,
        action="update_role_skill",
        target_type="job_role_skill",
        target_id=rs.id,
        metadata={"job_role": role.title, "skill_name": rs.skill_name},
    )
    db.commit()
    return {
        "id": rs.id,
        "job_role_id": rs.job_role_id,
        "job_role_title": role.title,
        "skill_name": rs.skill_name,
        "skill_group": rs.skill_group,
        "required_level": rs.required_level,
        "importance": rs.importance,
        "is_optional": bool(rs.is_optional),
        "learning_order": rs.learning_order,
    }


@router.delete("/role-skills/{role_skill_id}")
def delete_role_skill(
    role_skill_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("content:write")),
):
    rs = db.get(JobRoleSkill, role_skill_id)
    if not rs:
        raise HTTPException(status_code=404, detail="Role skill not found")
    name = rs.skill_name
    db.delete(rs)
    record_admin_audit(
        db,
        actor=actor,
        action="delete_role_skill",
        target_type="job_role_skill",
        target_id=role_skill_id,
        metadata={"skill_name": name},
    )
    db.commit()
    return {"message": "Role skill deleted"}


def _serialize_exam(exam: ExamCatalog) -> dict[str, Any]:
    return {
        "id": exam.id,
        "name": exam.name,
        "category": exam.category,
        "exam_code": exam.exam_code,
        "relevant_branches": safe_json_loads(exam.relevant_branches_json, []),
        "is_branch_specific": bool(exam.is_branch_specific),
        "description": exam.description,
        "sections": safe_json_loads(exam.sections_json, []),
        "syllabus": safe_json_loads(exam.syllabus_json, {}),
        "official_url": exam.official_url,
        "availability_period": exam.availability_period,
        "official_notice": exam.official_notice,
        "is_active": bool(exam.is_active),
    }


@router.get("/exams")
def list_admin_exams(
    category: str | None = Query(default=None),
    branch: str | None = Query(default=None),
    search: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("content:read")),
):
    ensure_catalog_seeded(db)
    rows = db.query(ExamCatalog).order_by(ExamCatalog.category.asc(), ExamCatalog.name.asc()).all()
    serialized = [_serialize_exam(e) for e in rows]
    filtered = []
    term = search.strip().lower() if search and search.strip() else ""
    cat_filter = category.strip().lower() if category and category.strip() else ""
    branch_filter = branch.strip().upper() if branch and branch.strip() else ""

    for item in serialized:
        if cat_filter and item["category"].lower() != cat_filter:
            continue
        if is_active is not None and item["is_active"] != is_active:
            continue
        if branch_filter and branch_filter not in [str(b).upper() for b in item["relevant_branches"]]:
            continue
        if term and term not in item["name"].lower() and term not in (item["exam_code"] or "").lower() and term not in item["description"].lower():
            continue
        filtered.append(item)
    return filtered


@router.post("/exams", status_code=201)
def create_admin_exam(
    payload: AdminExamIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("content:write")),
):
    if db.query(ExamCatalog).filter(func.lower(ExamCatalog.name) == payload.name.strip().lower()).first():
        raise HTTPException(status_code=409, detail="Examination with this name already exists")

    branches = [b.strip().upper() for b in payload.relevant_branches if b.strip()]
    exam = ExamCatalog(
        name=payload.name.strip(),
        category=payload.category.strip(),
        exam_code=payload.exam_code.strip().upper() if payload.exam_code else None,
        relevant_branches_json=json.dumps(branches),
        is_branch_specific=payload.is_branch_specific,
        description=payload.description.strip(),
        sections_json=json.dumps(payload.sections),
        syllabus_json=json.dumps(payload.syllabus),
        official_url=payload.official_url,
        availability_period=payload.availability_period.strip() if payload.availability_period else None,
        official_notice=payload.official_notice.strip(),
        is_active=payload.is_active,
    )
    db.add(exam)
    db.flush()
    record_admin_audit(
        db,
        actor=actor,
        action="create_exam",
        target_type="exam_catalog",
        target_id=exam.id,
        metadata={"name": exam.name, "exam_code": exam.exam_code},
    )
    db.commit()
    db.refresh(exam)
    return _serialize_exam(exam)


@router.put("/exams/{exam_id}")
def update_admin_exam(
    exam_id: int,
    payload: AdminExamIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("content:write")),
):
    exam = db.get(ExamCatalog, exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Examination not found")
    clash = (
        db.query(ExamCatalog)
        .filter(func.lower(ExamCatalog.name) == payload.name.strip().lower(), ExamCatalog.id != exam_id)
        .first()
    )
    if clash:
        raise HTTPException(status_code=409, detail="Another examination already uses this name")

    branches = [b.strip().upper() for b in payload.relevant_branches if b.strip()]
    exam.name = payload.name.strip()
    exam.category = payload.category.strip()
    exam.exam_code = payload.exam_code.strip().upper() if payload.exam_code else None
    exam.relevant_branches_json = json.dumps(branches)
    exam.is_branch_specific = payload.is_branch_specific
    exam.description = payload.description.strip()
    exam.sections_json = json.dumps(payload.sections)
    exam.syllabus_json = json.dumps(payload.syllabus)
    exam.official_url = payload.official_url
    exam.availability_period = payload.availability_period.strip() if payload.availability_period else None
    exam.official_notice = payload.official_notice.strip()
    exam.is_active = payload.is_active

    record_admin_audit(
        db,
        actor=actor,
        action="update_exam",
        target_type="exam_catalog",
        target_id=exam.id,
        metadata={"name": exam.name, "exam_code": exam.exam_code, "is_active": exam.is_active},
    )
    db.commit()
    db.refresh(exam)
    return _serialize_exam(exam)


@router.patch("/exams/{exam_id}/status")
def toggle_admin_exam_status(
    exam_id: int,
    payload: AdminStatusUpdateIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("content:write")),
):
    exam = db.get(ExamCatalog, exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Examination not found")
    exam.is_active = payload.is_active
    record_admin_audit(
        db,
        actor=actor,
        action="toggle_exam_status",
        target_type="exam_catalog",
        target_id=exam.id,
        metadata={"name": exam.name, "is_active": exam.is_active},
    )
    db.commit()
    db.refresh(exam)
    return _serialize_exam(exam)


def _get_or_create_admin_quiz_bank(db: Session, admin_user: User) -> Quiz:
    quiz = (
        db.query(Quiz)
        .filter(Quiz.title == "Admin Quiz Question Bank", Quiz.quiz_type == "admin_bank")
        .first()
    )
    if quiz:
        return quiz
    quiz = Quiz(
        user_id=admin_user.id,
        title="Admin Quiz Question Bank",
        topic="General",
        difficulty="medium",
        quiz_type="admin_bank",
        scheduled_date=datetime.now(timezone.utc).date(),
        status="active",
    )
    db.add(quiz)
    db.flush()
    return quiz


def _serialize_quiz_question(q: QuizQuestion) -> dict[str, Any]:
    return {
        "id": q.id,
        "quiz_id": q.quiz_id,
        "topic": q.topic,
        "difficulty": q.difficulty,
        "question_format": q.question_format,
        "question_text": q.question_text,
        "options": safe_json_loads(q.options_json, []),
        "correct_answer": q.correct_answer,
        "explanation": q.explanation,
        "is_active": bool(q.is_active),
    }


@router.get("/quiz-questions")
def list_quiz_questions(
    topic: str | None = Query(default=None),
    difficulty: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("assessments:read")),
):
    query = db.query(QuizQuestion)
    if topic and topic.strip():
        query = query.filter(QuizQuestion.topic.ilike(f"%{topic.strip()}%"))
    if difficulty and difficulty.strip():
        query = query.filter(QuizQuestion.difficulty == difficulty.strip().lower())
    if is_active is not None:
        query = query.filter(QuizQuestion.is_active.is_(is_active))
    rows = query.order_by(QuizQuestion.id.desc()).all()
    if search and search.strip():
        term = search.strip().lower()
        rows = [
            r
            for r in rows
            if term in r.topic.lower() or term in r.question_text.lower() or term in r.correct_answer.lower()
        ]
    return [_serialize_quiz_question(r) for r in rows]


@router.post("/quiz-questions", status_code=201)
def create_quiz_question(
    payload: AdminQuizQuestionIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("assessments:write")),
):
    bank = _get_or_create_admin_quiz_bank(db, actor)
    q = QuizQuestion(
        quiz_id=bank.id,
        topic=payload.topic.strip(),
        difficulty=payload.difficulty,
        question_format=payload.question_format,
        question_text=payload.question_text.strip(),
        options_json=json.dumps(payload.options),
        correct_answer=payload.correct_answer.strip(),
        explanation=payload.explanation.strip(),
        is_active=payload.is_active,
    )
    db.add(q)
    db.flush()
    record_admin_audit(
        db,
        actor=actor,
        action="create_quiz_question",
        target_type="quiz_question",
        target_id=q.id,
        metadata={"topic": q.topic, "difficulty": q.difficulty},
    )
    db.commit()
    db.refresh(q)
    return _serialize_quiz_question(q)


@router.put("/quiz-questions/{question_id}")
def update_quiz_question(
    question_id: int,
    payload: AdminQuizQuestionIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("assessments:write")),
):
    q = db.get(QuizQuestion, question_id)
    if not q:
        raise HTTPException(status_code=404, detail="Quiz question not found")
    q.topic = payload.topic.strip()
    q.difficulty = payload.difficulty
    q.question_format = payload.question_format
    q.question_text = payload.question_text.strip()
    q.options_json = json.dumps(payload.options)
    q.correct_answer = payload.correct_answer.strip()
    q.explanation = payload.explanation.strip()
    q.is_active = payload.is_active

    record_admin_audit(
        db,
        actor=actor,
        action="update_quiz_question",
        target_type="quiz_question",
        target_id=q.id,
        metadata={"topic": q.topic, "is_active": q.is_active},
    )
    db.commit()
    db.refresh(q)
    return _serialize_quiz_question(q)


@router.patch("/quiz-questions/{question_id}/status")
def toggle_quiz_question_status(
    question_id: int,
    payload: AdminStatusUpdateIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("assessments:write")),
):
    q = db.get(QuizQuestion, question_id)
    if not q:
        raise HTTPException(status_code=404, detail="Quiz question not found")
    q.is_active = payload.is_active
    record_admin_audit(
        db,
        actor=actor,
        action="toggle_quiz_question_status",
        target_type="quiz_question",
        target_id=q.id,
        metadata={"is_active": q.is_active},
    )
    db.commit()
    db.refresh(q)
    return _serialize_quiz_question(q)


@router.delete("/quiz-questions/{question_id}")
def delete_quiz_question(
    question_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("assessments:write")),
):
    q = db.get(QuizQuestion, question_id)
    if not q:
        raise HTTPException(status_code=404, detail="Quiz question not found")
    topic = q.topic
    db.delete(q)
    record_admin_audit(
        db,
        actor=actor,
        action="delete_quiz_question",
        target_type="quiz_question",
        target_id=question_id,
        metadata={"topic": topic},
    )
    db.commit()
    return {"message": "Quiz question deleted"}


# ---------------------------------------------------------------------------
# 4. AI Agent & System Health Monitoring
# ---------------------------------------------------------------------------
@router.get("/monitoring/ai-health")
def get_ai_agent_health(
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("analytics:read")),
):
    logs = db.query(AgentExecutionLog).order_by(AgentExecutionLog.id.desc()).all()
    total = len(logs)
    fallback_count = sum(1 for row in logs if row.execution_mode == "structured_fallback")
    llm_count = sum(1 for row in logs if row.execution_mode == "llm")
    failed_count = sum(1 for row in logs if row.status in {"failed", "error"})
    avg_latency = round(sum(row.latency_ms for row in logs) / total, 1) if total else 0.0
    fallback_rate = round((fallback_count / total) * 100.0, 1) if total else 0.0

    by_agent_map: dict[str, dict[str, Any]] = {}
    for row in logs:
        bucket = by_agent_map.setdefault(
            row.agent_name,
            {
                "agent_name": row.agent_name,
                "total": 0,
                "llm_count": 0,
                "fallback_count": 0,
                "failed_count": 0,
                "latency_sum": 0,
            },
        )
        bucket["total"] += 1
        bucket["latency_sum"] += int(row.latency_ms or 0)
        if row.execution_mode == "llm":
            bucket["llm_count"] += 1
        elif row.execution_mode == "structured_fallback":
            bucket["fallback_count"] += 1
        if row.status in {"failed", "error"}:
            bucket["failed_count"] += 1

    by_agent = [
        {
            "agent_name": b["agent_name"],
            "total": b["total"],
            "llm_count": b["llm_count"],
            "fallback_count": b["fallback_count"],
            "failed_count": b["failed_count"],
            "avg_latency_ms": round(b["latency_sum"] / b["total"], 1) if b["total"] else 0.0,
        }
        for b in sorted(by_agent_map.values(), key=lambda item: item["total"], reverse=True)
    ]

    recent = [
        {
            "id": row.id,
            "agent_name": row.agent_name,
            "intent": row.intent,
            "execution_mode": row.execution_mode,
            "status": row.status,
            "latency_ms": row.latency_ms,
            "has_langsmith_trace": bool(row.langsmith_run_id),
            "error_summary": (row.error_message[:160] if row.error_message else None),
            "created_at": row.created_at,
        }
        for row in logs[:20]
    ]

    return {
        "total_executions": total,
        "llm_executions": llm_count,
        "fallback_executions": fallback_count,
        "failed_executions": failed_count,
        "fallback_rate": fallback_rate,
        "avg_latency_ms": avg_latency,
        "by_agent": by_agent,
        "recent_executions": recent,
    }


@router.get("/monitoring/system-health")
def get_system_health(
    _: User = Depends(require_permission("analytics:read")),
):
    db_ok, db_reason = check_database_health()
    coding_caps = get_engine_capabilities()
    smtp_ready = is_smtp_configured()
    llm_ready = is_llm_configured()
    langsmith_ready = bool(settings.LANGSMITH_TRACING and settings.LANGSMITH_API_KEY)

    langs = coding_caps.get("languages", {})
    sandbox_available_count = sum(1 for lang in langs.values() if lang.get("available"))

    return {
        "api": {
            "status": "healthy",
            "environment": settings.APP_ENV,
            "version": settings.APP_VERSION,
        },
        "database": {
            "status": "healthy" if db_ok else "unavailable",
            "detail": "Connected to primary SQLAlchemy database." if db_ok else f"Check failed: {db_reason or 'unavailable'}",
        },
        "smtp": {
            "status": "configured" if smtp_ready else "not_configured",
            "host": settings.SMTP_HOST if smtp_ready else None,
            "port": settings.SMTP_PORT if smtp_ready else None,
            "detail": (
                "SMTP credentials configured in backend environment."
                if smtp_ready
                else "SMTP credentials are incomplete or not configured."
            ),
        },
        "llm": {
            "status": "configured" if llm_ready else "fallback_only",
            "model": settings.LLM_MODEL,
            "custom_base_url": bool(settings.LLM_BASE_URL),
            "langsmith_tracing": langsmith_ready,
            "detail": (
                f"LLM provider configured ({settings.LLM_MODEL})."
                if llm_ready
                else "LLM API key not configured; agents run in structured fallback mode."
            ),
        },
        "coding_sandbox": {
            "status": "healthy" if sandbox_available_count == len(langs) and langs else "degraded",
            "provider": coding_caps.get("provider"),
            "sandbox_configured": bool(coding_caps.get("sandbox_configured")),
            "languages": langs,
        },
        "checked_at": datetime.now(timezone.utc),
    }


# ---------------------------------------------------------------------------
# 5. Append-Only Audit Logs (Read-Only)
# ---------------------------------------------------------------------------
@router.get("/audit-logs")
def list_admin_audit_logs(
    actor_email: str | None = Query(default=None),
    action: str | None = Query(default=None),
    target_type: str | None = Query(default=None),
    status: str | None = Query(default=None),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=5, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("audit:read")),
):
    start_dt, end_dt = _parse_date_bounds(date_from, date_to)
    query = db.query(AdminAuditLog)
    if actor_email and actor_email.strip():
        query = query.filter(AdminAuditLog.actor_email.ilike(f"%{actor_email.strip()}%"))
    if action and action.strip():
        query = query.filter(AdminAuditLog.action.ilike(f"%{action.strip()}%"))
    if target_type and target_type.strip():
        query = query.filter(AdminAuditLog.target_type == target_type.strip())
    if status and status.strip():
        query = query.filter(AdminAuditLog.status == status.strip())
    if start_dt:
        query = query.filter(AdminAuditLog.created_at >= start_dt)
    if end_dt:
        query = query.filter(AdminAuditLog.created_at <= end_dt)

    total = query.count()
    rows = (
        query.order_by(AdminAuditLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    items = [
        AdminAuditLogOut(
            id=row.id,
            actor_id=row.actor_id,
            actor_email=row.actor_email,
            actor_admin_role=row.actor_admin_role,
            action=row.action,
            target_type=row.target_type,
            target_id=row.target_id,
            status=row.status,
            metadata=safe_json_loads(row.metadata_json, {}),
            created_at=row.created_at,
        )
        for row in rows
    ]
    return {"total": total, "page": page, "page_size": page_size, "items": items}


# ---------------------------------------------------------------------------
# 6. Minimal Admin RBAC Matrix & Role Assignment
# ---------------------------------------------------------------------------
@router.get("/rbac/roles")
def get_rbac_matrix(
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    admins = db.query(User).filter(User.role == "admin").order_by(User.id.asc()).all()
    return {
        "current_admin_role": normalize_admin_role(current_admin),
        "current_permissions": get_user_permissions(current_admin),
        "roles": [
            {
                "role": role,
                "label": ADMIN_ROLE_LABELS[role],
                "description": ADMIN_ROLE_DESCRIPTIONS[role],
                "permissions": sorted(ADMIN_ROLE_PERMISSIONS[role]),
            }
            for role in ADMIN_ROLES
        ],
        "admins": [
            {
                "id": a.id,
                "full_name": a.full_name,
                "email": a.email,
                "admin_role": normalize_admin_role(a),
                "is_active": bool(a.is_active),
                "permissions": get_user_permissions(a),
            }
            for a in admins
        ],
    }


@router.patch("/rbac/admins/{admin_id}")
def assign_admin_role(
    admin_id: int,
    payload: AdminRoleAssignIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("admin:manage")),
):
    target = db.query(User).filter(User.id == admin_id, User.role == "admin").first()
    if not target:
        raise HTTPException(status_code=404, detail="Administrator account not found")

    current_target_role = normalize_admin_role(target)
    if current_target_role == "super_admin" and payload.admin_role != "super_admin":
        active_super_admins = [
            a
            for a in db.query(User).filter(User.role == "admin", User.is_active.is_(True)).all()
            if normalize_admin_role(a) == "super_admin" and a.id != target.id
        ]
        if not active_super_admins:
            raise HTTPException(
                status_code=400,
                detail="Cannot demote the last active Super Admin. At least one active Super Admin must remain.",
            )

    previous_role = current_target_role
    target.admin_role = payload.admin_role
    record_admin_audit(
        db,
        actor=actor,
        action="assign_admin_role",
        target_type="admin_user",
        target_id=target.id,
        metadata={"previous_role": previous_role, "new_role": payload.admin_role, "target_email": target.email},
    )
    db.commit()
    db.refresh(target)
    return {
        "id": target.id,
        "full_name": target.full_name,
        "email": target.email,
        "admin_role": normalize_admin_role(target),
        "is_active": bool(target.is_active),
        "permissions": get_user_permissions(target),
    }
