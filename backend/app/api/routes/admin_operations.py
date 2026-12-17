"""Admin Operations API: Support Inbox, Resource Verification, Catalogs CRUD, AI/System Health, Audit Logs, and RBAC."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, time, timezone
import ipaddress
import json
import socket
from typing import Any
import urllib.error
import urllib.request
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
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
from app.models.assessment import Assessment, AssessmentAnswer, AssessmentAttempt, AssessmentQuestion
from app.models.career import Career
from app.models.career_recommendation import AcademicBranch, BranchCareerMapping, JobRoleSkill
from app.models.coding import CodingAssessmentAttempt
from app.models.contact import ContactInquiry
from app.models.module2 import (
    AgentExecutionLog,
    AssessmentResult,
    ExamCatalog,
    JobRole,
    LearningRoadmap,
    Quiz,
    QuizAttempt,
    QuizQuestion,
    RoadmapTask,
)
from app.models.progress import Progress
from app.models.resource import LearningResource
from app.models.settings_support import SupportTicket
from app.models.skill import CareerSkill, Skill
from app.models.user import StudentProfile, User
from app.schemas.admin import (
    AdminAIQuestionGenerateIn,
    AdminAnswerReviewIn,
    AdminAuditLogOut,
    AdminBranchIn,
    AdminBranchMappingIn,
    AdminBranchStatusIn,
    AdminCareerSkillIn,
    AdminExamIn,
    AdminPracticalAssessmentIn,
    AdminPracticalQuestionIn,
    AdminQuestionVerifyIn,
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
from app.services.branch_assessment_catalog import (
    DEFAULT_BRANCH_SUBJECTS,
    get_branch_catalog_with_subjects,
    validate_generated_question_item,
)
from app.services.branch_question_bank_seed import (
    _get_or_create_practical_bank_container,
    ensure_branch_question_banks_seeded,
)
from app.services.code_executor import get_engine_capabilities
from app.services.email_service import is_smtp_configured
from app.services.export_service import build_csv_bytes, build_xlsx_bytes
from app.services.skill_standardization import find_overlapping_skill, standardize_skill_name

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
def _is_safe_public_http_url(url: str) -> tuple[bool, str | None]:
    parsed = urlparse(url)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
        return False, "Invalid HTTP/HTTPS URL"
    hostname = parsed.hostname.lower()
    if hostname in {"localhost", "127.0.0.1", "::1"} or hostname.endswith(".local"):
        return False, "Internal or loopback hosts cannot be probed"
    try:
        resolved = socket.getaddrinfo(hostname, None)
        for entry in resolved:
            ip_str = entry[4][0]
            ip_obj = ipaddress.ip_address(ip_str)
            if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved:
                return False, "Private network targets cannot be probed"
    except OSError:
        # DNS failure will be reported cleanly by the probe itself
        pass
    return True, None


def _probe_http_link(url: str) -> dict[str, Any]:
    """Perform live HTTP reachability probe without auto-marking educational quality."""
    safe, err_reason = _is_safe_public_http_url(url)
    if not safe:
        return {"reachable": False, "http_status": None, "error": err_reason}

    headers = {"User-Agent": "CareerPilot-LinkVerifier/1.0"}
    for method in ("HEAD", "GET"):
        req = urllib.request.Request(url, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                code = int(getattr(resp, "status", 200) or 200)
                if 200 <= code < 400:
                    return {"reachable": True, "http_status": code, "error": None}
                return {"reachable": False, "http_status": code, "error": f"HTTP {code}"}
        except urllib.error.HTTPError as exc:
            if method == "HEAD" and exc.code in {403, 405, 501}:
                continue
            return {"reachable": False, "http_status": int(exc.code), "error": f"HTTP {exc.code}"}
        except Exception as exc:
            return {"reachable": False, "http_status": None, "error": str(exc)[:180]}
    return {"reachable": False, "http_status": None, "error": "Link unreachable"}


def _serialize_resource(res: LearningResource, skill_map: dict[int, str], user_map: dict[int, str]) -> dict[str, Any]:
    v_status = getattr(res, "verification_status", None) or ("verified" if res.is_verified else "pending")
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
        "verification_status": v_status,
        "last_check_http_status": getattr(res, "last_check_http_status", None),
        "verification_error": getattr(res, "verification_error", None),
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
    verification_status: str | None = Query(default=None),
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
    if verification_status and verification_status.strip():
        query = query.filter(LearningResource.verification_status == verification_status.strip().lower())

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
        verification_status="pending",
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


@router.post("/resources/{resource_id}/check-link")
def check_admin_resource_link(
    resource_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("content:write")),
):
    """Run live HTTP link reachability probe and update resource link diagnostics."""
    res = db.get(LearningResource, resource_id)
    if not res:
        raise HTTPException(status_code=404, detail="Learning resource not found")

    probe = _probe_http_link(res.url)
    res.last_check_http_status = probe["http_status"]
    if not probe["reachable"]:
        res.is_verified = False
        res.verification_status = "broken"
        res.verification_error = probe["error"] or "URL inaccessible"
    else:
        res.verification_error = None
        if res.verification_status == "broken":
            res.verification_status = "pending"

    record_admin_audit(
        db,
        actor=actor,
        action="check_resource_link",
        target_type="learning_resource",
        target_id=res.id,
        metadata={
            "reachable": probe["reachable"],
            "http_status": probe["http_status"],
            "verification_status": res.verification_status,
        },
    )
    db.commit()
    db.refresh(res)
    skill_map = {s.id: s.name for s in db.query(Skill).filter(Skill.id == res.skill_id).all()} if res.skill_id else {}
    verifier_name = u.full_name if res.verified_by_id and (u := db.get(User, res.verified_by_id)) else None
    user_map = {res.verified_by_id: verifier_name} if res.verified_by_id and verifier_name else {}
    return {"probe": probe, "resource": _serialize_resource(res, skill_map, user_map)}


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

    target_status = payload.status
    if target_status is None:
        if payload.is_verified is True:
            target_status = "verified"
        elif payload.is_verified is False:
            target_status = "unverified"
        else:
            raise HTTPException(status_code=422, detail="Provide verification status or is_verified flag")

    if target_status == "verified" and payload.run_link_check:
        probe = _probe_http_link(res.url)
        res.last_check_http_status = probe["http_status"]
        if not probe["reachable"]:
            res.is_verified = False
            res.verification_status = "broken"
            res.verification_error = probe["error"] or "Live link verification failed"
            record_admin_audit(
                db,
                actor=actor,
                action="verify_resource_failed_link",
                target_type="learning_resource",
                target_id=res.id,
                metadata={"http_status": probe["http_status"], "error": res.verification_error},
            )
            db.commit()
            raise HTTPException(
                status_code=400,
                detail=f"Cannot mark verified: link check failed ({res.verification_error}). Marked as broken.",
            )

    if target_status == "verified":
        res.is_verified = True
        res.verification_status = "verified"
        res.verification_error = None
        res.last_verified_at = datetime.now(timezone.utc)
        res.verified_by_id = actor.id
        action_name = "reverify_resource" if payload.reverify else "verify_resource"
    elif target_status == "broken":
        res.is_verified = False
        res.verification_status = "broken"
        res.verification_error = payload.verification_error or "Marked broken by administrator"
        action_name = "mark_resource_broken"
    elif target_status == "pending":
        res.is_verified = False
        res.verification_status = "pending"
        res.verification_error = None
        action_name = "mark_resource_pending"
    else:
        res.is_verified = False
        res.verification_status = "unverified"
        res.verification_error = payload.verification_error
        action_name = "unverify_resource"

    record_admin_audit(
        db,
        actor=actor,
        action=action_name,
        target_type="learning_resource",
        target_id=res.id,
        metadata={
            "title": res.title,
            "is_verified": res.is_verified,
            "verification_status": res.verification_status,
        },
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
    out = []
    for b in branches:
        code_u = (b.code or "").strip().upper()
        stored_subjs = safe_json_loads(getattr(b, "subjects_json", "[]"), [])
        defaults = DEFAULT_BRANCH_SUBJECTS.get(code_u, {}).get("practical_subjects", [])
        out.append(
            {
                "id": b.id,
                "code": b.code,
                "name": b.name,
                "description": b.description,
                "subjects": stored_subjs if stored_subjs else defaults,
                "is_active": bool(b.is_active),
                "mapped_roles_count": int(counts.get(b.id, 0)),
            }
        )
    return out


@router.post("/branches", status_code=201)
def create_admin_branch(
    payload: AdminBranchIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("content:write")),
):
    code = payload.code.strip().upper()
    if db.query(AcademicBranch).filter(func.upper(AcademicBranch.code) == code).first():
        raise HTTPException(status_code=409, detail="Academic branch code already exists")
    clean_subjects = [s.strip() for s in (payload.subjects or []) if s and s.strip()]
    branch = AcademicBranch(
        code=code,
        name=payload.name.strip(),
        description=payload.description.strip() if payload.description else None,
        subjects_json=json.dumps(clean_subjects),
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
    defaults = DEFAULT_BRANCH_SUBJECTS.get(code, {}).get("practical_subjects", [])
    return {
        "id": branch.id,
        "code": branch.code,
        "name": branch.name,
        "description": branch.description,
        "subjects": clean_subjects or defaults,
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
    clean_subjects = [s.strip() for s in (payload.subjects or []) if s and s.strip()]
    if payload.subjects is not None:
        branch.subjects_json = json.dumps(clean_subjects)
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
    defaults = DEFAULT_BRANCH_SUBJECTS.get(code, {}).get("practical_subjects", [])
    return {
        "id": branch.id,
        "code": branch.code,
        "name": branch.name,
        "description": branch.description,
        "subjects": clean_subjects or safe_json_loads(branch.subjects_json, defaults) or defaults,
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

    linked_skill = find_overlapping_skill(db, skill_name)
    canonical_name = linked_skill.name if linked_skill else standardize_skill_name(skill_name)
    rs = JobRoleSkill(
        job_role_id=payload.job_role_id,
        skill_id=linked_skill.id if linked_skill else None,
        skill_name=canonical_name,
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

    linked_skill = find_overlapping_skill(db, skill_name)
    canonical_name = linked_skill.name if linked_skill else standardize_skill_name(skill_name)
    rs.job_role_id = payload.job_role_id
    rs.skill_id = linked_skill.id if linked_skill else None
    rs.skill_name = canonical_name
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
        "subject": getattr(q, "subject", None),
        "branch_code": getattr(q, "branch_code", None),
        "category": getattr(q, "category", "branch"),
        "difficulty": q.difficulty,
        "question_format": q.question_format,
        "question_text": q.question_text,
        "options": safe_json_loads(q.options_json, []),
        "correct_answer": q.correct_answer,
        "explanation": q.explanation,
        "marks": float(getattr(q, "marks", 1.0) or 1.0),
        "negative_marks": float(getattr(q, "negative_marks", 0.0) or 0.0),
        "related_roles": safe_json_loads(getattr(q, "related_roles_json", "[]"), []),
        "programming_required": bool(getattr(q, "programming_required", False)),
        "question_source": getattr(q, "question_source", "curated"),
        "verification_status": getattr(q, "verification_status", "verified"),
        "is_bank_item": bool(getattr(q, "is_bank_item", False)),
        "is_active": bool(q.is_active),
    }


def _serialize_practical_question(q: AssessmentQuestion) -> dict[str, Any]:
    return {
        "id": q.id,
        "assessment_id": q.assessment_id,
        "branch_code": getattr(q, "branch_code", None),
        "subject": getattr(q, "subject", None),
        "topic": getattr(q, "topic", None),
        "difficulty": q.difficulty,
        "question_type": q.question_type,
        "answer_format": getattr(q, "answer_format", q.question_type),
        "programming_required": bool(getattr(q, "programming_required", False)),
        "question": q.question,
        "options": safe_json_loads(q.options_json, []),
        "unit": getattr(q, "unit", None),
        "expected_numeric": getattr(q, "expected_numeric", None),
        "tolerance": getattr(q, "tolerance", None),
        "rubric": safe_json_loads(getattr(q, "rubric_json", None), None),
        "min_length": getattr(q, "min_length", None),
        "max_length": getattr(q, "max_length", None),
        "correct_answer": q.correct_answer,
        "explanation": q.explanation,
        "related_roles": safe_json_loads(getattr(q, "related_roles_json", "[]"), []),
        "marks": float(getattr(q, "marks", 5.0) or 5.0),
        "question_source": getattr(q, "question_source", "curated"),
        "verification_status": getattr(q, "verification_status", "verified"),
        "is_active": bool(getattr(q, "is_active", True)),
        "is_bank_item": bool(getattr(q, "is_bank_item", False)),
        "created_at": q.created_at,
    }


@router.get("/quiz-questions")
def list_quiz_questions(
    topic: str | None = Query(default=None),
    subject: str | None = Query(default=None),
    branch_code: str | None = Query(default=None),
    category: str | None = Query(default=None),
    difficulty: str | None = Query(default=None),
    verification_status: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("assessments:read")),
):
    ensure_branch_question_banks_seeded(db)
    query = db.query(QuizQuestion)
    if topic and topic.strip():
        query = query.filter(QuizQuestion.topic.ilike(f"%{topic.strip()}%"))
    if subject and subject.strip():
        query = query.filter(QuizQuestion.subject.ilike(f"%{subject.strip()}%"))
    if branch_code and branch_code.strip():
        query = query.filter(func.upper(QuizQuestion.branch_code) == branch_code.strip().upper())
    if category and category.strip():
        query = query.filter(QuizQuestion.category == category.strip().lower())
    if difficulty and difficulty.strip():
        query = query.filter(QuizQuestion.difficulty == difficulty.strip().lower())
    if verification_status and verification_status.strip():
        query = query.filter(QuizQuestion.verification_status == verification_status.strip().lower())
    if is_active is not None:
        query = query.filter(QuizQuestion.is_active.is_(is_active))
    rows = query.order_by(QuizQuestion.id.desc()).all()
    if search and search.strip():
        term = search.strip().lower()
        rows = [
            r
            for r in rows
            if term in r.topic.lower()
            or term in (r.subject or "").lower()
            or term in (r.branch_code or "").lower()
            or term in r.question_text.lower()
            or term in r.correct_answer.lower()
        ]
    return [_serialize_quiz_question(r) for r in rows]


@router.post("/quiz-questions", status_code=201)
def create_quiz_question(
    payload: AdminQuizQuestionIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("assessments:write")),
):
    ensure_branch_question_banks_seeded(db)
    bank = _get_or_create_admin_quiz_bank(db, actor)
    branch_u = (payload.branch_code or ("COMMON" if payload.category == "common" else "CSE")).strip().upper()
    q = QuizQuestion(
        quiz_id=bank.id,
        topic=payload.topic.strip(),
        subject=(payload.subject or payload.topic).strip(),
        branch_code=branch_u,
        category=payload.category,
        difficulty=payload.difficulty,
        question_format=payload.question_format,
        question_text=payload.question_text.strip(),
        options_json=json.dumps(payload.options),
        correct_answer=payload.correct_answer.strip(),
        explanation=payload.explanation.strip(),
        marks=payload.marks,
        negative_marks=payload.negative_marks,
        related_roles_json=json.dumps(payload.related_roles),
        programming_required=payload.programming_required,
        question_source="admin",
        verification_status=payload.verification_status,
        is_bank_item=True,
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
        metadata={"topic": q.topic, "branch_code": q.branch_code, "difficulty": q.difficulty},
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
    q.subject = (payload.subject or payload.topic).strip()
    q.branch_code = (payload.branch_code or ("COMMON" if payload.category == "common" else "CSE")).strip().upper()
    q.category = payload.category
    q.difficulty = payload.difficulty
    q.question_format = payload.question_format
    q.question_text = payload.question_text.strip()
    q.options_json = json.dumps(payload.options)
    q.correct_answer = payload.correct_answer.strip()
    q.explanation = payload.explanation.strip()
    q.marks = payload.marks
    q.negative_marks = payload.negative_marks
    q.related_roles_json = json.dumps(payload.related_roles)
    q.programming_required = payload.programming_required
    q.verification_status = payload.verification_status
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
# 3B. Practical Question Bank, AI Review Queue, Practical Assessments & Answer Review
# ---------------------------------------------------------------------------
@router.get("/practical-questions")
def list_practical_questions(
    branch_code: str | None = Query(default=None),
    subject: str | None = Query(default=None),
    answer_format: str | None = Query(default=None),
    difficulty: str | None = Query(default=None),
    verification_status: str | None = Query(default=None),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("assessments:read")),
):
    ensure_branch_question_banks_seeded(db)
    query = db.query(AssessmentQuestion).filter(AssessmentQuestion.is_bank_item.is_(True))
    if branch_code and branch_code.strip():
        query = query.filter(func.upper(AssessmentQuestion.branch_code) == branch_code.strip().upper())
    if subject and subject.strip():
        query = query.filter(AssessmentQuestion.subject.ilike(f"%{subject.strip()}%"))
    if answer_format and answer_format.strip():
        query = query.filter(AssessmentQuestion.answer_format == answer_format.strip().lower())
    if difficulty and difficulty.strip():
        query = query.filter(AssessmentQuestion.difficulty == difficulty.strip().lower())
    if verification_status and verification_status.strip():
        query = query.filter(AssessmentQuestion.verification_status == verification_status.strip().lower())
    rows = query.order_by(AssessmentQuestion.id.desc()).all()
    if search and search.strip():
        term = search.strip().lower()
        rows = [
            r
            for r in rows
            if term in r.question.lower()
            or term in (r.subject or "").lower()
            or term in (r.topic or "").lower()
            or term in (r.branch_code or "").lower()
        ]
    return [_serialize_practical_question(r) for r in rows]


@router.post("/practical-questions", status_code=201)
def create_practical_question(
    payload: AdminPracticalQuestionIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("assessments:write")),
):
    ensure_branch_question_banks_seeded(db)
    container = _get_or_create_practical_bank_container(db)
    fmt = payload.answer_format.lower()
    expected_num = payload.expected_numeric
    correct_ans = payload.correct_answer.strip()
    if fmt == "numerical":
        if expected_num is None:
            raise HTTPException(status_code=422, detail="Numerical questions require expected_numeric")
        if not correct_ans:
            correct_ans = str(expected_num)

    q = AssessmentQuestion(
        assessment_id=container.id,
        question=payload.question.strip(),
        question_type=fmt,
        difficulty=payload.difficulty,
        options_json=json.dumps(payload.options),
        correct_answer=correct_ans or ("; ".join((payload.rubric or {}).get("key_concepts", []))),
        explanation=payload.explanation.strip(),
        assessment_category="practical",
        branch_code=payload.branch_code.strip().upper(),
        subject=payload.subject.strip(),
        topic=payload.topic.strip(),
        related_roles_json=json.dumps(payload.related_roles),
        answer_format=fmt,
        programming_required=payload.programming_required,
        unit=payload.unit.strip() if payload.unit else None,
        expected_numeric=expected_num,
        tolerance=payload.tolerance,
        rubric_json=json.dumps(payload.rubric) if payload.rubric else None,
        min_length=payload.min_length,
        max_length=payload.max_length,
        marks=payload.marks,
        question_source="admin",
        verification_status=payload.verification_status,
        is_active=payload.is_active,
        is_bank_item=True,
    )
    db.add(q)
    db.flush()
    record_admin_audit(
        db,
        actor=actor,
        action="create_practical_question",
        target_type="assessment_question",
        target_id=q.id,
        metadata={"branch_code": q.branch_code, "subject": q.subject, "answer_format": q.answer_format},
    )
    db.commit()
    db.refresh(q)
    return _serialize_practical_question(q)


@router.put("/practical-questions/{question_id}")
def update_practical_question(
    question_id: int,
    payload: AdminPracticalQuestionIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("assessments:write")),
):
    q = db.get(AssessmentQuestion, question_id)
    if not q:
        raise HTTPException(status_code=404, detail="Practical question not found")
    fmt = payload.answer_format.lower()
    if fmt == "numerical" and payload.expected_numeric is None:
        raise HTTPException(status_code=422, detail="Numerical questions require expected_numeric")
    q.branch_code = payload.branch_code.strip().upper()
    q.subject = payload.subject.strip()
    q.topic = payload.topic.strip()
    q.difficulty = payload.difficulty
    q.answer_format = fmt
    q.question_type = fmt
    q.programming_required = payload.programming_required
    q.question = payload.question.strip()
    q.options_json = json.dumps(payload.options)
    q.unit = payload.unit.strip() if payload.unit else None
    q.expected_numeric = payload.expected_numeric
    q.tolerance = payload.tolerance
    q.rubric_json = json.dumps(payload.rubric) if payload.rubric else q.rubric_json
    q.min_length = payload.min_length
    q.max_length = payload.max_length
    q.correct_answer = payload.correct_answer.strip() or (
        str(payload.expected_numeric) if payload.expected_numeric is not None else q.correct_answer
    )
    q.explanation = payload.explanation.strip()
    q.related_roles_json = json.dumps(payload.related_roles)
    q.marks = payload.marks
    q.verification_status = payload.verification_status
    q.is_active = payload.is_active

    record_admin_audit(
        db,
        actor=actor,
        action="update_practical_question",
        target_type="assessment_question",
        target_id=q.id,
        metadata={"branch_code": q.branch_code, "verification_status": q.verification_status},
    )
    db.commit()
    db.refresh(q)
    return _serialize_practical_question(q)


@router.patch("/practical-questions/{question_id}/verify")
def verify_practical_question(
    question_id: int,
    payload: AdminQuestionVerifyIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("assessments:write")),
):
    q = db.get(AssessmentQuestion, question_id)
    if not q:
        raise HTTPException(status_code=404, detail="Practical question not found")
    q.verification_status = payload.verification_status
    if payload.is_active is not None:
        q.is_active = payload.is_active
    record_admin_audit(
        db,
        actor=actor,
        action="verify_practical_question",
        target_type="assessment_question",
        target_id=q.id,
        metadata={"verification_status": q.verification_status, "is_active": q.is_active},
    )
    db.commit()
    db.refresh(q)
    return _serialize_practical_question(q)


@router.delete("/practical-questions/{question_id}")
def delete_practical_question(
    question_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("assessments:write")),
):
    q = db.get(AssessmentQuestion, question_id)
    if not q:
        raise HTTPException(status_code=404, detail="Practical question not found")
    subj = q.subject
    db.delete(q)
    record_admin_audit(
        db,
        actor=actor,
        action="delete_practical_question",
        target_type="assessment_question",
        target_id=question_id,
        metadata={"subject": subj},
    )
    db.commit()
    return {"message": "Practical question deleted"}


@router.post("/practical-questions/generate-ai", status_code=201)
def generate_ai_questions_for_review(
    payload: AdminAIQuestionGenerateIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("assessments:write")),
):
    """Generate draft AI questions, validate relevance/structure, and queue as pending_review for admin approval."""
    from pydantic import BaseModel, Field
    from app.agents.llm_client import invoke_structured_llm

    ensure_branch_question_banks_seeded(db)
    branch_u = payload.branch_code.strip().upper()
    subj = payload.subject.strip()
    topic = payload.topic.strip()

    class _AIDraftItem(BaseModel):
        question: str
        answer_format: str = payload.answer_format
        options: list[str] = Field(default_factory=list)
        expected_numeric: float | None = None
        tolerance: float | None = None
        unit: str | None = None
        key_concepts: list[str] = Field(default_factory=list)
        correct_answer: str
        explanation: str

    class _AIDraftBatch(BaseModel):
        items: list[_AIDraftItem] = Field(min_length=1, max_length=5)

    llm_batch, mode, _rid = invoke_structured_llm(
        system_prompt=(
            "You are a senior engineering curriculum author. Generate strictly accurate, unambiguous "
            "questions for the specified academic branch, subject, topic, and format. Never fabricate facts."
        ),
        user_prompt=(
            f"Kind: {payload.kind} | Branch: {branch_u} | Subject: {subj} | Topic: {topic} | "
            f"Difficulty: {payload.difficulty} | Format: {payload.answer_format} | Count: {payload.count}"
        ),
        schema_model=_AIDraftBatch,
        run_name="admin_ai_question_generator",
        temperature=0.3,
    )

    draft_items: list[dict[str, Any]] = []
    if llm_batch and llm_batch.items:
        draft_items = [it.model_dump() for it in llm_batch.items[: payload.count]]
    else:
        # Deterministic template fallback draft clearly marked pending_review for admin verification
        for idx in range(payload.count):
            if payload.kind == "quiz" or payload.answer_format == "mcq":
                draft_items.append(
                    {
                        "question": f"[{branch_u} - {subj}] Conceptual review {idx + 1} on {topic}: Which engineering principle governs primary design verification?",
                        "answer_format": "mcq",
                        "options": [
                            f"Apply {topic} standard governing equations & safety checks",
                            "Ignore boundary conditions during analysis",
                            "Skip experimental validation",
                            "Assume zero environmental variance",
                        ],
                        "correct_answer": f"Apply {topic} standard governing equations & safety checks",
                        "explanation": f"Template draft for {subj} ({topic}); verify wording and domain parameters before publishing.",
                    }
                )
            elif payload.answer_format == "numerical":
                draft_items.append(
                    {
                        "question": f"[{branch_u} - {subj}] Draft numerical problem #{idx + 1} in {topic}: Calculate the nominal system output when input factor equals 10 units at 2x gain.",
                        "answer_format": "numerical",
                        "expected_numeric": 20.0,
                        "tolerance": 0.1,
                        "unit": "units",
                        "correct_answer": "20.0",
                        "explanation": "Template numerical draft (10 x 2 = 20.0). Edit parameters before marking verified.",
                    }
                )
            else:
                draft_items.append(
                    {
                        "question": f"[{branch_u} - {subj}] Case analysis #{idx + 1} on {topic}: Diagnose a real-world system bottleneck and justify your corrective engineering plan.",
                        "answer_format": "written",
                        "key_concepts": [topic.lower(), "validation", "trade-off", "mitigation"],
                        "correct_answer": f"{topic}; validation; trade-off; mitigation",
                        "explanation": f"Written case draft for {subj} ({topic}). Review rubric keywords before publishing.",
                    }
                )

    created: list[dict[str, Any]] = []
    if payload.kind == "quiz":
        bank = _get_or_create_admin_quiz_bank(db, actor)
        existing_prompts = {row[0].strip().lower() for row in db.query(QuizQuestion.question_text).all() if row[0]}
        for spec in draft_items:
            q_item = {**spec, "question_text": spec["question"]}
            valid, _reason, _status = validate_generated_question_item(
                q_item,
                kind="quiz",
                programming_required=payload.programming_required,
                existing_prompts=existing_prompts,
            )
            if not valid:
                continue
            existing_prompts.add(spec["question"].strip().lower())
            q = QuizQuestion(
                quiz_id=bank.id,
                topic=topic,
                subject=subj,
                branch_code=branch_u,
                category="common" if branch_u == "COMMON" else "branch",
                difficulty=payload.difficulty if payload.difficulty in {"easy", "medium", "hard"} else "medium",
                question_format="mcq",
                question_text=spec["question"],
                options_json=json.dumps(spec.get("options", [])),
                correct_answer=spec["correct_answer"],
                explanation=spec["explanation"],
                question_source="ai_generated" if mode == "llm" else "ai_draft_template",
                verification_status="pending_review",
                is_bank_item=True,
                is_active=True,
            )
            db.add(q)
            db.flush()
            created.append(_serialize_quiz_question(q))
    else:
        container = _get_or_create_practical_bank_container(db)
        existing_prompts = {row[0].strip().lower() for row in db.query(AssessmentQuestion.question).all() if row[0]}
        for spec in draft_items:
            valid, _reason, _status = validate_generated_question_item(
                spec,
                kind="practical",
                programming_required=payload.programming_required,
                existing_prompts=existing_prompts,
            )
            if not valid:
                continue
            existing_prompts.add(spec["question"].strip().lower())
            fmt = spec.get("answer_format", payload.answer_format)
            rubric_obj = {"key_concepts": spec.get("key_concepts", [])} if fmt == "written" else None
            q = AssessmentQuestion(
                assessment_id=container.id,
                question=spec["question"],
                question_type=fmt,
                answer_format=fmt,
                difficulty=payload.difficulty if payload.difficulty in {"beginner", "intermediate", "advanced"} else "intermediate",
                options_json=json.dumps(spec.get("options", [])),
                unit=spec.get("unit"),
                expected_numeric=spec.get("expected_numeric"),
                tolerance=spec.get("tolerance"),
                rubric_json=json.dumps(rubric_obj) if rubric_obj else None,
                min_length=50 if fmt == "written" else None,
                max_length=1500 if fmt == "written" else None,
                correct_answer=spec["correct_answer"],
                explanation=spec["explanation"],
                assessment_category="practical",
                branch_code=branch_u,
                subject=subj,
                topic=topic,
                programming_required=payload.programming_required,
                marks=5.0,
                question_source="ai_generated" if mode == "llm" else "ai_draft_template",
                verification_status="pending_review",
                is_active=True,
                is_bank_item=True,
            )
            db.add(q)
            db.flush()
            created.append(_serialize_practical_question(q))

    record_admin_audit(
        db,
        actor=actor,
        action="generate_ai_questions",
        target_type="question_bank",
        target_id=None,
        metadata={"kind": payload.kind, "branch_code": branch_u, "generated_count": len(created), "mode": mode},
    )
    db.commit()
    return {"generated_count": len(created), "mode": mode, "items": created}


@router.get("/practical-assessments")
def list_admin_practical_assessments(
    branch_code: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("assessments:read")),
):
    query = db.query(Assessment).filter(Assessment.assessment_mode != "question_bank")
    if branch_code and branch_code.strip():
        query = query.filter(func.upper(Assessment.branch_code) == branch_code.strip().upper())
    rows = query.order_by(Assessment.id.desc()).limit(50).all()
    q_counts = dict(
        db.query(AssessmentQuestion.assessment_id, func.count(AssessmentQuestion.id))
        .group_by(AssessmentQuestion.assessment_id)
        .all()
    )
    return [
        {
            "id": a.id,
            "title": a.title,
            "description": a.description,
            "assessment_mode": getattr(a, "assessment_mode", "practical"),
            "branch_code": getattr(a, "branch_code", None),
            "subject": getattr(a, "subject", None),
            "topic": getattr(a, "topic", None),
            "target_role": getattr(a, "target_role", None),
            "difficulty": a.difficulty,
            "duration_minutes": getattr(a, "duration_minutes", 20),
            "total_marks": float(getattr(a, "total_marks", 0.0) or 0.0),
            "is_published": bool(getattr(a, "is_published", True)),
            "question_count": int(q_counts.get(a.id, 0)),
            "created_at": a.created_at,
        }
        for a in rows
    ]


@router.post("/practical-assessments", status_code=201)
def create_admin_practical_assessment(
    payload: AdminPracticalAssessmentIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("assessments:write")),
):
    a = Assessment(
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        assessment_mode="practical",
        branch_code=payload.branch_code.strip().upper() if payload.branch_code else None,
        subject=payload.subject.strip() if payload.subject else None,
        topic=payload.topic.strip() if payload.topic else None,
        target_role=payload.target_role.strip() if payload.target_role else None,
        difficulty=payload.difficulty,
        duration_minutes=payload.duration_minutes,
        is_published=payload.is_published,
        created_by=actor.id,
    )
    db.add(a)
    db.flush()

    total_marks = 0.0
    if payload.question_ids:
        src_qs = db.query(AssessmentQuestion).filter(AssessmentQuestion.id.in_(payload.question_ids)).all()
        for sq in src_qs:
            total_marks += float(getattr(sq, "marks", 5.0) or 5.0)
            db.add(
                AssessmentQuestion(
                    assessment_id=a.id,
                    question=sq.question,
                    question_type=sq.question_type,
                    difficulty=sq.difficulty,
                    options_json=sq.options_json,
                    correct_answer=sq.correct_answer,
                    explanation=sq.explanation,
                    assessment_category="practical",
                    branch_code=sq.branch_code,
                    subject=sq.subject,
                    topic=sq.topic,
                    related_roles_json=sq.related_roles_json,
                    answer_format=sq.answer_format,
                    programming_required=sq.programming_required,
                    unit=sq.unit,
                    expected_numeric=sq.expected_numeric,
                    tolerance=sq.tolerance,
                    rubric_json=sq.rubric_json,
                    min_length=sq.min_length,
                    max_length=sq.max_length,
                    marks=sq.marks,
                    question_source=sq.question_source,
                    verification_status="verified",
                    is_active=True,
                    is_bank_item=False,
                )
            )
    a.total_marks = round(total_marks, 1)
    record_admin_audit(
        db,
        actor=actor,
        action="create_practical_assessment",
        target_type="assessment",
        target_id=a.id,
        metadata={"title": a.title, "branch_code": a.branch_code, "questions": len(payload.question_ids)},
    )
    db.commit()
    db.refresh(a)
    return {
        "id": a.id,
        "title": a.title,
        "branch_code": a.branch_code,
        "subject": a.subject,
        "difficulty": a.difficulty,
        "duration_minutes": a.duration_minutes,
        "total_marks": a.total_marks,
        "is_published": a.is_published,
    }


@router.patch("/assessment-answers/{answer_id}/review")
def review_student_written_answer(
    answer_id: int,
    payload: AdminAnswerReviewIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("assessments:write")),
):
    ans = db.get(AssessmentAnswer, answer_id)
    if not ans:
        raise HTTPException(status_code=404, detail="Assessment answer not found")
    ans.marks_awarded = min(float(ans.max_marks or 100.0), float(payload.marks_awarded))
    ans.is_correct = payload.is_correct
    ans.evaluation_status = "admin_reviewed"
    if payload.feedback:
        ans.feedback = payload.feedback.strip()

    attempt = db.get(AssessmentAttempt, ans.attempt_id)
    if attempt:
        all_ans = db.query(AssessmentAnswer).filter(AssessmentAnswer.attempt_id == attempt.id).all()
        attempt.score = sum(1 for a in all_ans if a.is_correct)
        obtained = sum(float(getattr(a, "marks_awarded", 0.0) or 0.0) for a in all_ans)
        max_m = sum(float(getattr(a, "max_marks", 1.0) or 1.0) for a in all_ans)
        still_pending = any(getattr(a, "evaluation_status", "evaluated") == "needs_review" for a in all_ans)
        res_row = db.query(AssessmentResult).filter(AssessmentResult.attempt_id == attempt.id).first()
        if res_row:
            res_row.score = attempt.score
            res_row.obtained_marks = round(obtained, 2)
            res_row.max_marks = round(max_m, 2)
            res_row.percentage = round((obtained / max_m) * 100.0, 1) if max_m > 0 else 0.0
            res_row.needs_review = still_pending

    record_admin_audit(
        db,
        actor=actor,
        action="review_assessment_answer",
        target_type="assessment_answer",
        target_id=ans.id,
        metadata={"marks_awarded": ans.marks_awarded, "is_correct": ans.is_correct},
    )
    db.commit()
    return {
        "id": ans.id,
        "marks_awarded": ans.marks_awarded,
        "is_correct": ans.is_correct,
        "evaluation_status": ans.evaluation_status,
        "feedback": ans.feedback,
    }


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


# ---------------------------------------------------------------------------
# 7. Central Career-to-Skill Mappings (Reuse Existing Skills Without Duplicates)
# ---------------------------------------------------------------------------
@router.get("/career-skills")
def list_career_skills(
    career_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("content:read")),
):
    query = db.query(CareerSkill).options(
        joinedload(CareerSkill.career),
        joinedload(CareerSkill.skill),
    )
    if career_id is not None:
        query = query.filter(CareerSkill.career_id == career_id)
    rows = query.order_by(CareerSkill.career_id.asc(), CareerSkill.importance.desc()).all()
    return [
        {
            "id": cs.id,
            "career_id": cs.career_id,
            "career_title": cs.career.title if cs.career else "",
            "skill_id": cs.skill_id,
            "skill_name": cs.skill.name if cs.skill else "",
            "skill_category": cs.skill.category if cs.skill else None,
            "importance": cs.importance,
            "required_level": cs.required_level,
        }
        for cs in rows
    ]


@router.post("/career-skills", status_code=201)
def create_career_skill_mapping(
    payload: AdminCareerSkillIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("content:write")),
):
    career = db.get(Career, payload.career_id)
    skill = db.get(Skill, payload.skill_id)
    if not career or not skill:
        raise HTTPException(status_code=404, detail="Career or Skill not found in central catalog")

    existing = (
        db.query(CareerSkill)
        .filter(CareerSkill.career_id == payload.career_id, CareerSkill.skill_id == payload.skill_id)
        .first()
    )
    if existing:
        existing.importance = payload.importance
        existing.required_level = payload.required_level
        action_name = "update_career_skill"
        target_id = existing.id
    else:
        existing = CareerSkill(
            career_id=payload.career_id,
            skill_id=payload.skill_id,
            importance=payload.importance,
            required_level=payload.required_level,
        )
        db.add(existing)
        db.flush()
        action_name = "create_career_skill"
        target_id = existing.id

    record_admin_audit(
        db,
        actor=actor,
        action=action_name,
        target_type="career_skill",
        target_id=target_id,
        metadata={"career": career.title, "skill": skill.name, "importance": payload.importance},
    )
    db.commit()
    return {
        "id": existing.id,
        "career_id": existing.career_id,
        "career_title": career.title,
        "skill_id": existing.skill_id,
        "skill_name": skill.name,
        "skill_category": skill.category,
        "importance": existing.importance,
        "required_level": existing.required_level,
    }


@router.delete("/career-skills/{mapping_id}")
def delete_career_skill_mapping(
    mapping_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("content:write")),
):
    row = db.get(CareerSkill, mapping_id)
    if not row:
        raise HTTPException(status_code=404, detail="Career-skill mapping not found")
    db.delete(row)
    record_admin_audit(
        db,
        actor=actor,
        action="delete_career_skill",
        target_type="career_skill",
        target_id=mapping_id,
    )
    db.commit()
    return {"message": "Career-skill mapping deleted"}


# ---------------------------------------------------------------------------
# 8. Consolidated Assessment Results (Written, Coding, Quiz)
# ---------------------------------------------------------------------------
@router.get("/assessments/results")
def list_assessment_results(
    search: str | None = Query(default=None),
    assessment_type: str | None = Query(default=None),
    branch_code: str | None = Query(default=None),
    subject: str | None = Query(default=None),
    difficulty: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("assessments:read")),
):
    term = search.strip().lower() if search and search.strip() else ""
    branch_u = branch_code.strip().upper() if branch_code and branch_code.strip() else ""
    subj_l = subject.strip().lower() if subject and subject.strip() else ""
    diff_l = difficulty.strip().lower() if difficulty and difficulty.strip() else ""

    coding_rows = (
        db.query(CodingAssessmentAttempt)
        .options(joinedload(CodingAssessmentAttempt.user))
        .order_by(CodingAssessmentAttempt.id.desc())
        .all()
    )
    submitted_coding = [a for a in coding_rows if a.status in {"submitted", "auto_submitted"}]
    passed_coding = sum(1 for a in submitted_coding if a.percentage >= 50.0)
    coding_diff_counter = Counter((a.difficulty or "medium").lower() for a in coding_rows)
    coding_lang_counter = Counter((a.default_language or "python").lower() for a in coding_rows)
    coding_summary = {
        "total_attempts": len(coding_rows),
        "submitted_count": len(submitted_coding),
        "passed_count": passed_coding,
        "pass_rate": round((passed_coding / len(submitted_coding)) * 100.0, 1) if submitted_coding else 0.0,
        "avg_percentage": round(sum(a.percentage for a in submitted_coding) / len(submitted_coding), 1)
        if submitted_coding
        else 0.0,
        "by_difficulty": [{"label": k, "count": v} for k, v in coding_diff_counter.items()],
        "by_language": [{"label": k, "count": v} for k, v in coding_lang_counter.items()],
    }

    written_m2 = (
        db.query(AssessmentResult)
        .options(joinedload(AssessmentResult.user))
        .order_by(AssessmentResult.id.desc())
        .all()
    )
    linked_attempt_ids = {r.attempt_id for r in written_m2 if r.attempt_id}
    legacy_attempts = (
        db.query(AssessmentAttempt)
        .options(joinedload(AssessmentAttempt.user), joinedload(AssessmentAttempt.assessment))
        .filter(~AssessmentAttempt.id.in_(linked_attempt_ids) if linked_attempt_ids else True)
        .order_by(AssessmentAttempt.id.desc())
        .all()
    )

    quiz_rows = (
        db.query(QuizAttempt)
        .options(joinedload(QuizAttempt.user), joinedload(QuizAttempt.quiz))
        .order_by(QuizAttempt.id.desc())
        .all()
    )

    coding_results = [
        {
            "id": a.id,
            "type": "coding",
            "student_name": a.user.full_name if a.user else f"Student #{a.user_id}",
            "student_email": a.user.email if a.user else "",
            "title": a.title,
            "difficulty": a.difficulty,
            "language": a.default_language,
            "score": a.obtained_marks,
            "max_score": a.total_marks,
            "percentage": a.percentage,
            "status": a.status,
            "created_at": a.submitted_at or a.started_at,
        }
        for a in coding_rows
    ]

    written_results = [
        {
            "id": r.id,
            "type": "written",
            "student_name": r.user.full_name if r.user else f"Student #{r.user_id}",
            "student_email": r.user.email if r.user else "",
            "branch_code": getattr(r, "branch_code", None),
            "subject": getattr(r, "subject", None),
            "difficulty": getattr(r, "difficulty", None),
            "answer_format": getattr(r, "answer_format", None),
            "title": r.topic,
            "category": r.assessment_category,
            "score": getattr(r, "obtained_marks", 0.0) or r.score,
            "max_score": getattr(r, "max_marks", 0.0) or r.total_questions,
            "percentage": r.percentage,
            "status": "needs_review" if getattr(r, "needs_review", False) else "completed",
            "created_at": r.created_at,
        }
        for r in written_m2
    ] + [
        {
            "id": att.id,
            "type": "written",
            "student_name": att.user.full_name if att.user else f"Student #{att.user_id}",
            "student_email": att.user.email if att.user else "",
            "branch_code": getattr(att.assessment, "branch_code", None) if att.assessment else None,
            "subject": getattr(att.assessment, "subject", None) if att.assessment else None,
            "difficulty": att.assessment.difficulty if att.assessment else None,
            "title": att.assessment.title if att.assessment else f"Assessment #{att.assessment_id}",
            "category": "written",
            "score": att.score,
            "max_score": att.total_questions,
            "percentage": round((att.score / att.total_questions) * 100.0, 1)
            if att.total_questions
            else 0.0,
            "status": att.status,
            "created_at": att.submitted_at or att.created_at,
        }
        for att in legacy_attempts
    ]

    quiz_results = [
        {
            "id": q.id,
            "type": "quiz",
            "student_name": q.user.full_name if q.user else f"Student #{q.user_id}",
            "student_email": q.user.email if q.user else "",
            "branch_code": getattr(q, "branch_code", None) or (getattr(q.quiz, "branch_code", None) if q.quiz else None),
            "subject": getattr(q, "subject", None) or (getattr(q.quiz, "subject", None) if q.quiz else None),
            "category": getattr(q, "category", None) or (getattr(q.quiz, "category", None) if q.quiz else "branch"),
            "title": q.quiz.topic if q.quiz else f"Quiz #{q.quiz_id}",
            "difficulty": getattr(q, "difficulty", None) or (q.quiz.difficulty if q.quiz else "medium"),
            "score": q.score,
            "max_score": q.total_questions,
            "percentage": q.percentage,
            "status": "completed",
            "created_at": q.completed_at,
        }
        for q in quiz_rows
    ]

    pending_answers_rows = (
        db.query(AssessmentAnswer, AssessmentQuestion, AssessmentAttempt, User)
        .join(AssessmentQuestion, AssessmentQuestion.id == AssessmentAnswer.question_id)
        .join(AssessmentAttempt, AssessmentAttempt.id == AssessmentAnswer.attempt_id)
        .join(User, User.id == AssessmentAttempt.user_id)
        .filter(AssessmentAnswer.evaluation_status == "needs_review")
        .order_by(AssessmentAnswer.id.desc())
        .limit(40)
        .all()
    )
    pending_review_answers = [
        {
            "answer_id": ans.id,
            "student_name": u.full_name,
            "student_email": u.email,
            "branch_code": q.branch_code,
            "subject": q.subject,
            "question": q.question,
            "submitted_answer": ans.answer,
            "marks_awarded": ans.marks_awarded,
            "max_marks": ans.max_marks,
            "feedback": ans.feedback,
        }
        for ans, q, _att, u in pending_answers_rows
    ]

    quiz_summary = {
        "total_quizzes": len(quiz_rows),
        "avg_percentage": round(sum(q.percentage for q in quiz_rows) / len(quiz_rows), 1) if quiz_rows else 0.0,
        "total_correct": sum(int(getattr(q, "correct_count", 0) or q.score or 0) for q in quiz_rows),
        "total_questions": sum(int(q.total_questions or 0) for q in quiz_rows),
    }

    def _matches(item: dict[str, Any]) -> bool:
        if assessment_type and item["type"] != assessment_type:
            return False
        if branch_u and (item.get("branch_code") or "").upper() != branch_u:
            return False
        if subj_l and subj_l not in (item.get("subject") or item.get("title") or "").lower():
            return False
        if diff_l and (item.get("difficulty") or "").lower() != diff_l:
            return False
        if not term:
            return True
        return (
            term in (item.get("student_name") or "").lower()
            or term in (item.get("student_email") or "").lower()
            or term in (item.get("title") or "").lower()
            or term in (item.get("subject") or "").lower()
        )

    return {
        "coding_summary": coding_summary,
        "quiz_summary": quiz_summary,
        "pending_review_answers": pending_review_answers,
        "coding_results": [r for r in coding_results if _matches(r)][:100],
        "written_results": [r for r in written_results if _matches(r)][:100],
        "quiz_results": [r for r in quiz_results if _matches(r)][:100],
    }


# ---------------------------------------------------------------------------
# 9. Detailed Filtered Reports & CSV / Excel (.xlsx) Export
# ---------------------------------------------------------------------------
def _build_filtered_report(
    db: Session,
    *,
    date_from: str | None = None,
    date_to: str | None = None,
    branch: str | None = None,
    career: str | None = None,
    assessment_id: int | None = None,
) -> dict[str, Any]:
    start_dt, end_dt = _parse_date_bounds(date_from, date_to)
    branch_norm = branch.strip().lower() if branch and branch.strip() else ""
    career_norm = career.strip().lower() if career and career.strip() else ""

    all_students = (
        db.query(User)
        .options(joinedload(User.profile))
        .filter(User.role == "student")
        .all()
    )
    filtered_students: list[User] = []
    for s in all_students:
        created = _as_utc(s.created_at)
        if start_dt and created and created < start_dt:
            continue
        if end_dt and created and created > end_dt:
            continue
        dept = (s.profile.department if s.profile else "") or ""
        goal = ((s.profile.target_job_role if s.profile else "") or (s.profile.career_goal if s.profile else "") or "")
        if branch_norm and dept.strip().lower() != branch_norm:
            continue
        if career_norm and career_norm not in goal.lower():
            continue
        filtered_students.append(s)

    student_ids = {s.id for s in filtered_students}
    student_lookup = {s.id: s for s in filtered_students}
    apply_student_scope = bool(branch_norm or career_norm)

    dept_counter: Counter[str] = Counter()
    grad_counter: Counter[str] = Counter()
    career_interest_counter: Counter[str] = Counter()
    reg_trend: Counter[str] = Counter()
    for s in filtered_students:
        if s.created_at:
            reg_trend[s.created_at.strftime("%Y-%m-%d")] += 1
        if s.profile:
            if s.profile.department:
                dept_counter[s.profile.department] += 1
            if s.profile.graduation_year:
                grad_counter[str(s.profile.graduation_year)] += 1
            goal = (s.profile.target_job_role or s.profile.career_goal or "").strip()
            if goal:
                career_interest_counter[goal] += 1

    def _in_scope(uid: int, ts: datetime | None) -> bool:
        if apply_student_scope and uid not in student_ids:
            return False
        utc_ts = _as_utc(ts)
        if start_dt and utc_ts and utc_ts < start_dt:
            return False
        if end_dt and utc_ts and utc_ts > end_dt:
            return False
        return True

    # Written/Daily Assessments
    ar_rows = db.query(AssessmentResult).all()
    filtered_ar = [
        r
        for r in ar_rows
        if _in_scope(r.user_id, r.created_at)
        and (assessment_id is None or r.assessment_id == assessment_id)
    ]
    avg_written_pct = round(sum(r.percentage for r in filtered_ar) / len(filtered_ar), 1) if filtered_ar else 0.0

    # Coding Assessments
    coding_rows = db.query(CodingAssessmentAttempt).all()
    filtered_coding = [
        c
        for c in coding_rows
        if _in_scope(c.user_id, c.submitted_at or c.started_at)
        and (assessment_id is None or c.linked_assessment_id == assessment_id)
    ]
    submitted_coding = [c for c in filtered_coding if c.status in {"submitted", "auto_submitted"}]
    passed_coding = sum(1 for c in submitted_coding if c.percentage >= 50.0)

    # Roadmaps
    roadmaps = [r for r in db.query(LearningRoadmap).all() if _in_scope(r.user_id, r.created_at)]
    completed_roadmaps = 0
    total_tasks = 0
    completed_tasks = 0
    for rm in roadmaps:
        tasks = db.query(RoadmapTask).filter(RoadmapTask.roadmap_id == rm.id).all()
        total_tasks += len(tasks)
        completed_tasks += sum(1 for t in tasks if t.completed)
        if rm.completion_status == "completed" or (tasks and all(t.completed for t in tasks)):
            completed_roadmaps += 1

    # Study Activity
    study_logs = [p for p in db.query(Progress).all() if _in_scope(p.user_id, datetime.combine(p.activity_date, time.min, tzinfo=timezone.utc) if p.activity_date else p.created_at)]
    study_by_status = Counter(p.status for p in study_logs)

    # Daily Quizzes (kept strictly separate from Practical & Coding)
    quiz_attempts = [qa for qa in db.query(QuizAttempt).all() if _in_scope(qa.user_id, qa.completed_at)]
    avg_quiz_pct = round(sum(q.percentage for q in quiz_attempts) / len(quiz_attempts), 1) if quiz_attempts else 0.0
    practical_by_format = [
        {"label": k or "practical", "count": v}
        for k, v in Counter((r.answer_format or "mixed") for r in filtered_ar).items()
    ]

    # AI Agent Usage
    ai_logs = [a for a in db.query(AgentExecutionLog).all() if _in_scope(a.user_id, a.created_at)]
    ai_by_agent = Counter(a.agent_name for a in ai_logs)
    ai_fallback = sum(1 for a in ai_logs if a.execution_mode != "llm")

    # Available filter options
    available_branches = sorted(
        {s.profile.department for s in all_students if s.profile and s.profile.department}
    )
    available_assessments = [
        {"id": a.id, "title": a.title}
        for a in db.query(Assessment).filter(Assessment.assessment_mode != "question_bank").order_by(Assessment.title.asc()).all()
    ]

    return {
        "filters": {
            "date_from": date_from,
            "date_to": date_to,
            "branch": branch,
            "career": career,
            "assessment_id": assessment_id,
        },
        "available_filters": {
            "branches": available_branches,
            "assessments": available_assessments,
        },
        "summary": {
            "students_matched": len(filtered_students),
            "active_students": sum(1 for s in filtered_students if s.is_active),
            "assessments_completed": len(filtered_ar),
            "avg_assessment_score": avg_written_pct,
            "coding_attempts": len(filtered_coding),
            "coding_pass_rate": round((passed_coding / len(submitted_coding)) * 100.0, 1)
            if submitted_coding
            else 0.0,
            "quizzes_completed": len(quiz_attempts),
            "avg_quiz_score": avg_quiz_pct,
            "roadmaps_total": len(roadmaps),
            "roadmaps_completed": completed_roadmaps,
            "study_activities": len(study_logs),
            "ai_executions": len(ai_logs),
            "ai_fallback_rate": round((ai_fallback / len(ai_logs)) * 100.0, 1) if ai_logs else 0.0,
        },
        "practical_format_breakdown": practical_by_format,
        "registration_trends": [{"label": k, "count": v} for k, v in sorted(reg_trend.items())],
        "branch_distribution": [{"label": k, "count": v} for k, v in dept_counter.most_common()],
        "graduation_year_distribution": [{"label": k, "count": v} for k, v in sorted(grad_counter.items())],
        "career_interest_trends": [{"label": k, "count": v} for k, v in career_interest_counter.most_common(12)],
        "study_activity_breakdown": [{"label": k, "count": v} for k, v in study_by_status.items()],
        "ai_usage_by_agent": [{"label": k, "count": v} for k, v in ai_by_agent.most_common()],
        "coding_by_difficulty": [
            {"label": k, "count": v}
            for k, v in Counter((c.difficulty or "medium") for c in filtered_coding).items()
        ],
        "roadmap_tasks": {"completed": completed_tasks, "total": total_tasks},
        "student_rows": [
            {
                "id": s.id,
                "full_name": s.full_name,
                "email": s.email,
                "branch": s.profile.department if s.profile else "",
                "graduation_year": s.profile.graduation_year if s.profile else "",
                "cgpa": s.profile.cgpa if s.profile else "",
                "target_job_role": (s.profile.target_job_role or s.profile.career_goal) if s.profile else "",
                "is_active": s.is_active,
                "created_at": s.created_at.isoformat() if s.created_at else "",
            }
            for s in filtered_students
        ],
        "assessment_rows": [
            {
                "id": r.id,
                "student_email": student_lookup[r.user_id].email if r.user_id in student_lookup else f"user#{r.user_id}",
                "topic": r.topic,
                "category": r.assessment_category,
                "score": r.score,
                "total": r.total_questions,
                "percentage": r.percentage,
                "created_at": r.created_at.isoformat() if r.created_at else "",
            }
            for r in filtered_ar
        ],
        "coding_rows": [
            {
                "id": c.id,
                "student_email": student_lookup[c.user_id].email if c.user_id in student_lookup else f"user#{c.user_id}",
                "title": c.title,
                "difficulty": c.difficulty,
                "language": c.default_language,
                "percentage": c.percentage,
                "status": c.status,
            }
            for c in filtered_coding
        ],
    }


@router.get("/reports/detailed")
def get_detailed_reports(
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    branch: str | None = Query(default=None),
    career: str | None = Query(default=None),
    assessment_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("analytics:read")),
):
    return _build_filtered_report(
        db,
        date_from=date_from,
        date_to=date_to,
        branch=branch,
        career=career,
        assessment_id=assessment_id,
    )


@router.get("/reports/export")
def export_detailed_reports(
    format: str = Query(default="csv", pattern="^(csv|xlsx)$"),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    branch: str | None = Query(default=None),
    career: str | None = Query(default=None),
    assessment_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("analytics:read")),
):
    report = _build_filtered_report(
        db,
        date_from=date_from,
        date_to=date_to,
        branch=branch,
        career=career,
        assessment_id=assessment_id,
    )

    record_admin_audit(
        db,
        actor=actor,
        action="export_analytics_report",
        target_type="analytics_report",
        metadata={"format": format, "branch": branch, "career": career},
    )
    db.commit()

    summary_rows = [[k, v] for k, v in report["summary"].items()]
    student_headers = ["ID", "Name", "Email", "Branch", "Grad Year", "CGPA", "Target Role", "Active", "Registered At"]
    student_rows = [
        [
            r["id"],
            r["full_name"],
            r["email"],
            r["branch"],
            r["graduation_year"],
            r["cgpa"],
            r["target_job_role"],
            "Yes" if r["is_active"] else "No",
            r["created_at"],
        ]
        for r in report["student_rows"]
    ]
    assess_headers = ["ID", "Student Email", "Topic", "Category", "Score", "Total", "Percentage", "Date"]
    assess_rows = [
        [r["id"], r["student_email"], r["topic"], r["category"], r["score"], r["total"], r["percentage"], r["created_at"]]
        for r in report["assessment_rows"]
    ]
    coding_headers = ["ID", "Student Email", "Title", "Difficulty", "Language", "Percentage", "Status"]
    coding_rows = [
        [r["id"], r["student_email"], r["title"], r["difficulty"], r["language"], r["percentage"], r["status"]]
        for r in report["coding_rows"]
    ]

    if format == "xlsx":
        payload = build_xlsx_bytes(
            [
                ("Summary", ["Metric", "Value"], summary_rows),
                ("Students", student_headers, student_rows),
                ("Assessments", assess_headers, assess_rows),
                ("Coding", coding_headers, coding_rows),
                ("AI Usage", ["Agent", "Executions"], [[x["label"], x["count"]] for x in report["ai_usage_by_agent"]]),
            ]
        )
        return Response(
            content=payload,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="careerpilot-analytics-report.xlsx"'},
        )

    csv_headers = ["Section", "Col1", "Col2", "Col3", "Col4", "Col5", "Col6", "Col7"]
    csv_rows: list[list[Any]] = [["Summary", k, v, "", "", "", "", ""] for k, v in report["summary"].items()]
    for r in report["student_rows"]:
        csv_rows.append(["Student", r["id"], r["full_name"], r["email"], r["branch"], r["graduation_year"], r["target_job_role"], "Active" if r["is_active"] else "Inactive"])
    for r in report["assessment_rows"]:
        csv_rows.append(["Assessment", r["id"], r["student_email"], r["topic"], r["category"], r["score"], r["total"], f"{r['percentage']}%"])
    for r in report["coding_rows"]:
        csv_rows.append(["Coding", r["id"], r["student_email"], r["title"], r["difficulty"], r["language"], f"{r['percentage']}%", r["status"]])

    csv_bytes = build_csv_bytes(csv_headers, csv_rows)
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="careerpilot-analytics-report.csv"'},
    )

