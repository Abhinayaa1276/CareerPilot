"""Service layer for persisting Contact Us inquiries."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.contact import ContactInquiry
from app.schemas.contact import ContactInquiryCreate


def create_contact_inquiry(db: Session, payload: ContactInquiryCreate) -> ContactInquiry:
    """Create and persist a contact inquiry record in the database."""
    inquiry = ContactInquiry(
        full_name=payload.full_name,
        email=str(payload.email).lower(),
        subject=payload.subject,
        message=payload.message,
    )
    try:
        db.add(inquiry)
        db.commit()
        db.refresh(inquiry)
        return inquiry
    except Exception:
        db.rollback()
        raise
