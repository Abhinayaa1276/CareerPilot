"""Module 1 authentication routes: registration, email verification, login, forgot/reset password."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_token_payload, get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    generate_reset_token,
    hash_password,
    hash_reset_token,
    verify_password,
)
from app.models.email_verification import EmailVerificationToken
from app.models.password_reset import PasswordResetToken
from app.models.revoked_token import RevokedToken
from app.models.user import StudentProfile, User
from app.schemas.auth import (
    AdminLoginIn,
    ForgotPasswordIn,
    LoginIn,
    LogoutOut,
    MessageOut,
    ResetPasswordIn,
    StudentRegisterIn,
    TokenOut,
    UserOut,
    VerifyEmailOut,
)
from app.services.email_service import (
    is_smtp_configured,
    send_password_reset_confirmation_email,
    send_password_reset_email,
    send_verification_email,
)

logger = logging.getLogger("careerpilot.auth")
router = APIRouter(tags=["Module 1 Authentication"])


@router.post("/student/register", response_model=UserOut, status_code=201)
async def student_register(data: StudentRegisterIn, db: Session = Depends(get_db)):
    """Register a student with email_verified=False and send a Gmail SMTP verification link."""
    if not is_smtp_configured():
        raise HTTPException(
            status_code=503,
            detail=(
                "Email verification requires Gmail SMTP configuration. Set SMTP_HOST, SMTP_PORT, "
                "SMTP_USER, SMTP_PASSWORD, and SMTP_FROM_EMAIL in backend/.env."
            ),
        )

    normalized_email = data.email.strip().lower()
    existing = db.query(User).filter(func.lower(User.email) == normalized_email).first()
    if existing:
        raise HTTPException(status_code=409, detail="Email is already registered")

    user = User(
        full_name=data.full_name,
        email=normalized_email,
        phone_number=data.phone_number,
        password_hash=hash_password(data.password),
        role="student",
        is_active=True,
        email_verified=False,
    )
    db.add(user)
    db.flush()

    education_summary = f"{data.degree} in {data.department} ({data.college_name})"
    profile = StudentProfile(
        user_id=user.id,
        college_name=data.college_name,
        university=data.university,
        degree=data.degree,
        department=data.department,
        academic_year=data.academic_year,
        graduation_year=data.graduation_year,
        cgpa=data.cgpa,
        education=education_summary[:160],
    )
    db.add(profile)

    raw_token = generate_reset_token()
    verification_token = EmailVerificationToken(
        user_id=user.id,
        token_hash=hash_reset_token(raw_token),
        expires_at=datetime.now(timezone.utc)
        + timedelta(minutes=settings.EMAIL_VERIFICATION_EXPIRE_MINUTES),
        is_used=False,
    )
    db.add(verification_token)
    db.flush()

    verification_link = f"{settings.frontend_origin}/verify-email?token={raw_token}"
    try:
        await send_verification_email(
            recipient_email=user.email,
            recipient_name=user.full_name,
            verification_link=verification_link,
        )
        db.commit()
    except Exception:
        db.rollback()
        raise

    db.refresh(user)
    return user


@router.get("/verify-email", response_model=VerifyEmailOut)
def verify_email(
    token: str = Query(..., min_length=10, max_length=256),
    db: Session = Depends(get_db),
):
    """Validate a single-use email verification token and mark email_verified=True."""
    token_hash = hash_reset_token(token.strip())
    record = (
        db.query(EmailVerificationToken)
        .filter(EmailVerificationToken.token_hash == token_hash)
        .first()
    )
    if not record or record.is_used:
        raise HTTPException(status_code=400, detail="Invalid or already used verification token")

    expires_at = record.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= datetime.now(timezone.utc):
        record.is_used = True
        record.used_at = datetime.now(timezone.utc)
        db.commit()
        raise HTTPException(status_code=400, detail="Verification token has expired")

    user = db.get(User, record.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User account not found")

    now = datetime.now(timezone.utc)
    user.email_verified = True
    record.is_used = True
    record.used_at = now
    db.commit()
    return VerifyEmailOut(
        message="Email verified successfully. You can now log in.",
        email=user.email,
    )


@router.post("/student/login", response_model=TokenOut)
def student_login(data: LoginIn, db: Session = Depends(get_db)):
    """Authenticate a verified student account with optional Remember Me session duration."""
    normalized_email = data.email.strip().lower()
    user = db.query(User).filter(func.lower(User.email) == normalized_email).first()
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    if user.role != "student":
        raise HTTPException(status_code=403, detail="Please use Admin Login for administrator accounts")
    if not user.email_verified:
        raise HTTPException(
            status_code=403,
            detail="Please verify your email address from the link sent to your inbox before logging in.",
        )
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Your student account has been deactivated")

    ttl = settings.REMEMBER_ME_EXPIRE_MINUTES if data.remember_me else settings.ACCESS_TOKEN_EXPIRE_MINUTES
    token = create_access_token(str(user.id), role=user.role, expires_minutes=ttl)
    return {"access_token": token, "token_type": "bearer", "user": user}


@router.post("/admin/login", response_model=TokenOut)
def admin_login(data: AdminLoginIn, db: Session = Depends(get_db)):
    """Authenticate an administrator account. Public admin registration is disabled."""
    normalized_email = data.email.strip().lower()
    user = db.query(User).filter(func.lower(User.email) == normalized_email).first()
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator privileges required")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Administrator account is deactivated")

    token = create_access_token(str(user.id), role=user.role)
    return {"access_token": token, "token_type": "bearer", "user": user}


@router.post("/forgot-password", response_model=MessageOut)
async def forgot_password(data: ForgotPasswordIn, db: Session = Depends(get_db)):
    """Generate a 15-minute single-use reset token and send a Gmail SMTP reset link."""
    if not is_smtp_configured():
        raise HTTPException(
            status_code=503,
            detail=(
                "Gmail SMTP is not configured. Configure SMTP_HOST, SMTP_PORT, SMTP_USER, "
                "SMTP_PASSWORD, and SMTP_FROM_EMAIL in backend/.env."
            ),
        )

    normalized_email = data.email.strip().lower()
    user = db.query(User).filter(func.lower(User.email) == normalized_email).first()

    if user and user.is_active:
        db.query(PasswordResetToken).filter(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.is_used.is_(False),
        ).update({"is_used": True, "used_at": datetime.now(timezone.utc)})

        raw_token = generate_reset_token()
        token_record = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_reset_token(raw_token),
            expires_at=datetime.now(timezone.utc)
            + timedelta(minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES),
            is_used=False,
        )
        db.add(token_record)
        db.flush()

        reset_link = f"{settings.frontend_origin}/reset-password?token={raw_token}"
        try:
            await send_password_reset_email(
                recipient_email=user.email,
                recipient_name=user.full_name,
                reset_link=reset_link,
            )
            db.commit()
        except Exception:
            db.rollback()
            raise

    return {
        "message": "If an active account exists for that email, a password reset link has been sent."
    }


@router.post("/reset-password", response_model=MessageOut)
async def reset_password(data: ResetPasswordIn, db: Session = Depends(get_db)):
    """Validate single-use reset token, update password hash, invalidate token, and send confirmation."""
    token_hash = hash_reset_token(data.token.strip())
    record = db.query(PasswordResetToken).filter(PasswordResetToken.token_hash == token_hash).first()

    if not record or record.is_used:
        raise HTTPException(status_code=400, detail="Invalid or already used password reset token")

    expires_at = record.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= datetime.now(timezone.utc):
        record.is_used = True
        record.used_at = datetime.now(timezone.utc)
        db.commit()
        raise HTTPException(status_code=400, detail="Password reset token has expired")

    user = db.get(User, record.user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=400, detail="Account is unavailable for password reset")

    now = datetime.now(timezone.utc)
    user.password_hash = hash_password(data.new_password)
    record.is_used = True
    record.used_at = now
    db.commit()

    if is_smtp_configured():
        try:
            await send_password_reset_confirmation_email(
                recipient_email=user.email,
                recipient_name=user.full_name,
            )
        except Exception as exc:
            logger.warning(
                "password_reset_confirmation_email_skipped user_id=%s error=%s",
                user.id,
                exc.__class__.__name__,
            )

    return {"message": "Your password has been reset successfully. Please sign in."}


@router.get("/me", response_model=UserOut)
def auth_me(user: User = Depends(get_current_user)):
    return user


@router.post("/logout", response_model=LogoutOut)
def auth_logout(
    payload: dict = Depends(get_current_token_payload),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    jti = payload.get("jti")
    exp_ts = payload.get("exp")
    expires_at = (
        datetime.fromtimestamp(exp_ts, tz=timezone.utc)
        if isinstance(exp_ts, (int, float))
        else datetime.now(timezone.utc)
    )
    if jti and not db.query(RevokedToken).filter(RevokedToken.jti == jti).first():
        db.add(RevokedToken(jti=jti, user_id=user.id, expires_at=expires_at))
        db.commit()
    return {"message": "Successfully logged out"}
