"""FastAPI routes for Contact Us inquiries."""
from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.contact import ContactInquiryCreate, ContactInquiryResponse
from app.services.contact_service import create_contact_inquiry

router = APIRouter(tags=["Contact"])


@router.post(
    "/contact",
    response_model=ContactInquiryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a Contact Us inquiry",
)
def submit_contact_inquiry(
    payload: ContactInquiryCreate,
    db: Session = Depends(get_db),
) -> ContactInquiryResponse:
    """Validate and save a student or visitor contact inquiry to SQLite."""
    inquiry = create_contact_inquiry(db=db, payload=payload)
    return ContactInquiryResponse(
        success=True,
        message="Your inquiry has been submitted successfully.",
        data=inquiry,
    )
