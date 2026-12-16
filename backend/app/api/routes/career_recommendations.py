"""Personalized branch-aware career & skill recommendation routes (/api/careers/*)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.career_recommendations import (
    AcademicBranchOut,
    CareerReadinessOut,
    PersonalizedRecommendationsOut,
    RecommendedJobRoleOut,
    RoleComparisonOut,
    SetTargetRoleIn,
    SkillGapSummaryOut,
    UpdateSkillStatusIn,
)
from app.services.recommendation_service import (
    build_personalized_recommendations,
    compare_roles_personalized,
    get_role_detail_personalized,
    list_catalog_roles_personalized,
    set_student_target_role,
    update_student_skill_status,
)

router = APIRouter(tags=["Career Recommendations"])


@router.get("/branches", response_model=list[AcademicBranchOut])
def get_academic_branches(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return supported academic engineering branches and mapped role counts."""
    payload = build_personalized_recommendations(db, current_user, sync_snapshot=False)
    return payload["available_branches"]


@router.get("/recommendations", response_model=PersonalizedRecommendationsOut)
def get_career_recommendations(
    branch: str | None = Query(default=None),
    search: str | None = Query(default=None),
    include_cross_branch: bool = Query(default=True),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return full personalized career roles, required skills, skill gaps, and readiness."""
    return build_personalized_recommendations(
        db,
        current_user,
        branch_filter=branch,
        search=search,
        include_cross_branch=include_cross_branch,
        sync_snapshot=True,
    )


@router.get("/roles", response_model=list[RecommendedJobRoleOut])
def list_personalized_roles(
    branch: str | None = Query(default=None),
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List job roles with personalized match percentage and missing skills for the authenticated student."""
    return list_catalog_roles_personalized(db, current_user, branch=branch, category=category, search=search)


@router.get("/roles/compare", response_model=RoleComparisonOut)
def compare_job_roles(
    role_ids: str = Query(..., description="Comma-separated job role IDs, e.g. 1,2,3"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Compare 2 to 4 job roles side-by-side against the student's current skills."""
    parsed: list[int] = []
    for part in role_ids.split(","):
        part = part.strip()
        if part.isdigit():
            parsed.append(int(part))
    if not parsed:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Provide at least one valid numeric role_id.")
    return compare_roles_personalized(db, current_user, parsed)


@router.get("/roles/{role_id}")
def get_role_details(
    role_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get detailed overview, eligibility, growth, and skill-match breakdown for a role."""
    detail = get_role_detail_personalized(db, current_user, role_id)
    if not detail:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job role not found.")
    return detail


@router.get("/roles/{role_id}/skills")
def get_role_skills(
    role_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get categorized required & optional skills for a role with student status comparison."""
    detail = get_role_detail_personalized(db, current_user, role_id)
    if not detail:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job role not found.")
    return {
        "role_id": role_id,
        "role_title": detail["role"]["title"],
        "skill_match_percent": detail["role"]["skill_match_percent"],
        "categorized_skills": detail["categorized_skills"],
        "skill_rows": detail["skill_rows"],
    }


@router.get("/skill-gaps", response_model=SkillGapSummaryOut)
def get_personalized_skill_gaps(
    role_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return categorized skill gap analysis for the student's target role or a preview role_id."""
    if role_id is not None:
        detail = get_role_detail_personalized(db, current_user, role_id)
        if not detail:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job role not found.")
        role_summary = detail["role"]
        skill_items = detail["skill_rows"]
        req_items = [s for s in skill_items if not s["is_optional"]]
        ordered_missing = [
            s["skill_name"]
            for s in sorted(req_items, key=lambda x: (0 if x["status"] == "learning" else 1, -x["importance"], x["learning_order"]))
            if s["status"] != "completed"
        ]
        return {
            "target_role": role_summary["title"],
            "role_id": role_summary["id"],
            "completion_percent": role_summary["skill_match_percent"],
            "completed_skills": [s["skill_name"] for s in req_items if s["status"] == "completed"],
            "learning_skills": [s["skill_name"] for s in req_items if s["status"] == "learning"],
            "not_started_skills": [s["skill_name"] for s in req_items if s["status"] == "not_started"],
            "missing_skills": ordered_missing,
            "recommended_learning_order": ordered_missing,
            "categorized_skills": detail["categorized_skills"],
            "skill_rows": skill_items,
        }
    payload = build_personalized_recommendations(db, current_user, sync_snapshot=False)
    return payload["skill_gap_analysis"]


@router.post("/target-role", response_model=PersonalizedRecommendationsOut)
def select_target_role(
    payload: SetTargetRoleIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Select or switch the student's target job role (allows cross-branch choices freely)."""
    if not payload.job_role_id and not (payload.target_role and payload.target_role.strip()):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Provide job_role_id or target_role.")
    return set_student_target_role(
        db,
        current_user,
        job_role_id=payload.job_role_id,
        target_role=payload.target_role,
        career_goal=payload.career_goal,
        preferred_domain=payload.preferred_domain,
        skill_level=payload.skill_level,
    )


@router.post("/skills/status", response_model=PersonalizedRecommendationsOut)
def update_skill_status(
    payload: UpdateSkillStatusIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update whether a skill is completed, learning, or not_started and recalculate gaps."""
    return update_student_skill_status(
        db,
        current_user,
        skill_name=payload.skill_name,
        status=payload.status,
        proficiency=payload.proficiency,
    )


@router.get("/readiness", response_model=CareerReadinessOut)
def get_career_readiness(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return personalized career readiness metrics for the authenticated student."""
    payload = build_personalized_recommendations(db, current_user, sync_snapshot=False)
    return payload["career_readiness"]
