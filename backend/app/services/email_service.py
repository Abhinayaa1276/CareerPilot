"""Asynchronous Gmail SMTP email delivery service using aiosmtplib."""
from __future__ import annotations

from email.message import EmailMessage
import html
import logging
import ssl

import aiosmtplib

from app.core.config import settings
from app.core.exceptions import ExternalServiceError

logger = logging.getLogger("careerpilot.email")


def is_smtp_configured() -> bool:
    return bool(
        settings.SMTP_HOST
        and settings.SMTP_PORT
        and settings.SMTP_USER
        and settings.SMTP_PASSWORD
        and (settings.SMTP_FROM_EMAIL or settings.SMTP_USER)
    )


def _render_html_shell(title: str, body_html: str) -> str:
    return f"""
    <!doctype html>
    <html>
      <body style="margin:0;padding:24px;background-color:#eff6ff;font-family:Inter,Arial,sans-serif;color:#0f172a;line-height:1.6;">
        <div style="max-width:560px;margin:0 auto;background:#ffffff;border:1px solid #dbeafe;border-radius:16px;overflow:hidden;box-shadow:0 10px 30px rgba(30,58,138,0.08);">
          <div style="background:linear-gradient(90deg,#1e3a8a,#2563eb);padding:20px 28px;color:#ffffff;">
            <div style="font-size:18px;font-weight:800;letter-spacing:-0.02em;">CareerPilot</div>
            <div style="font-size:12px;opacity:0.9;">AI-Powered Career Guidance &amp; Skill Roadmap</div>
          </div>
          <div style="padding:28px;">
            <h2 style="margin:0 0 12px 0;font-size:20px;color:#0f172a;">{html.escape(title)}</h2>
            {body_html}
          </div>
          <div style="padding:16px 28px;background:#f8fafc;border-top:1px solid #e2e8f0;font-size:12px;color:#64748b;">
            &copy; 2026 CareerPilot. Automated security email — please do not reply with passwords.
          </div>
        </div>
      </body>
    </html>
    """


async def _send_email(recipient_email: str, subject: str, plain_body: str, html_body: str) -> None:
    if not is_smtp_configured():
        raise ExternalServiceError(
            "Gmail SMTP is not configured. Set SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, "
            "and SMTP_FROM_EMAIL in backend/.env."
        )

    from_email = settings.SMTP_FROM_EMAIL or settings.SMTP_USER
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"{settings.SMTP_FROM_NAME} <{from_email}>"
    msg["To"] = recipient_email
    msg.set_content(plain_body)
    msg.add_alternative(html_body, subtype="html")

    tls_context = ssl.create_default_context()
    try:
        await aiosmtplib.send(
            msg,
            hostname=settings.SMTP_HOST,
            port=settings.SMTP_PORT,
            username=settings.SMTP_USER,
            password=settings.SMTP_PASSWORD,
            start_tls=settings.SMTP_USE_TLS and not settings.SMTP_USE_SSL,
            use_tls=settings.SMTP_USE_SSL,
            tls_context=tls_context,
            timeout=20,
        )
        logger.info("smtp_email_sent recipient=%s subject=%s", recipient_email, subject)
    except Exception as exc:
        logger.error("smtp_email_failed recipient=%s error=%s", recipient_email, exc.__class__.__name__)
        raise ExternalServiceError(
            "Unable to deliver email via Gmail SMTP. Verify SMTP_USER, 16-char Gmail App Password, and network connectivity."
        )


async def send_verification_email(
    recipient_email: str,
    recipient_name: str,
    verification_link: str,
) -> None:
    safe_name = html.escape(recipient_name)
    safe_link = html.escape(verification_link, quote=True)
    plain_body = (
        f"Hello {recipient_name},\n\n"
        "Welcome to CareerPilot! Please verify your student email address to activate your account.\n"
        f"Open this link to verify your email:\n\n{verification_link}\n\n"
        "This verification link expires in 24 hours and can only be used once.\n\n"
        "– CareerPilot Team"
    )
    body_html = f"""
    <p>Hello {safe_name},</p>
    <p>Welcome to <strong>CareerPilot</strong>! Please verify your email address to activate your student account and log in.</p>
    <p style="margin:24px 0;">
      <a href="{safe_link}" style="display:inline-block;background:#2563eb;color:#ffffff;padding:12px 22px;border-radius:10px;text-decoration:none;font-weight:600;">
        Verify Email Address
      </a>
    </p>
    <p style="font-size:13px;color:#475569;">
      If the button does not work, copy and paste this link into your browser:<br />
      <a href="{safe_link}" style="color:#2563eb;word-break:break-all;">{safe_link}</a>
    </p>
    <p style="font-size:12px;color:#64748b;">This link expires in 24 hours and is single-use.</p>
    """
    await _send_email(
        recipient_email=recipient_email,
        subject="Verify Your CareerPilot Student Account",
        plain_body=plain_body,
        html_body=_render_html_shell("Verify Your Email Address", body_html),
    )


async def send_password_reset_email(
    recipient_email: str,
    recipient_name: str,
    reset_link: str,
) -> None:
    safe_name = html.escape(recipient_name)
    safe_link = html.escape(reset_link, quote=True)
    ttl = settings.PASSWORD_RESET_EXPIRE_MINUTES
    plain_body = (
        f"Hello {recipient_name},\n\n"
        "We received a request to reset your CareerPilot password.\n"
        f"Open the link below within {ttl} minutes to choose a new password:\n\n"
        f"{reset_link}\n\n"
        "This link can only be used once. If you did not request a reset, you can safely ignore this email.\n\n"
        "– CareerPilot Team"
    )
    body_html = f"""
    <p>Hello {safe_name},</p>
    <p>We received a request to reset your CareerPilot password. Click the button below to set a new password:</p>
    <p style="margin:24px 0;">
      <a href="{safe_link}" style="display:inline-block;background:#2563eb;color:#ffffff;padding:12px 22px;border-radius:10px;text-decoration:none;font-weight:600;">
        Reset Password
      </a>
    </p>
    <p style="font-size:13px;color:#475569;">
      This link expires in <strong>{ttl} minutes</strong> and can only be used once.<br />
      <a href="{safe_link}" style="color:#2563eb;word-break:break-all;">{safe_link}</a>
    </p>
    <p style="font-size:12px;color:#64748b;">If you did not request this reset, no changes have been made to your account.</p>
    """
    await _send_email(
        recipient_email=recipient_email,
        subject="CareerPilot – Reset Your Password",
        plain_body=plain_body,
        html_body=_render_html_shell("Password Reset Request", body_html),
    )


async def send_password_reset_confirmation_email(
    recipient_email: str,
    recipient_name: str,
) -> None:
    safe_name = html.escape(recipient_name)
    login_link = f"{settings.frontend_origin}/student-login"
    safe_login = html.escape(login_link, quote=True)
    plain_body = (
        f"Hello {recipient_name},\n\n"
        "Your CareerPilot password has been updated successfully.\n"
        f"You can now sign in at: {login_link}\n\n"
        "If you did not make this change, contact support immediately.\n\n"
        "– CareerPilot Team"
    )
    body_html = f"""
    <p>Hello {safe_name},</p>
    <p>Your <strong>CareerPilot</strong> password was updated successfully.</p>
    <p style="margin:24px 0;">
      <a href="{safe_login}" style="display:inline-block;background:#1e3a8a;color:#ffffff;padding:12px 22px;border-radius:10px;text-decoration:none;font-weight:600;">
        Sign In to CareerPilot
      </a>
    </p>
    <p style="font-size:12px;color:#64748b;">If you did not perform this password change, please reset your password or contact support immediately.</p>
    """
    await _send_email(
        recipient_email=recipient_email,
        subject="CareerPilot – Password Changed Confirmation",
        plain_body=plain_body,
        html_body=_render_html_shell("Password Updated Successfully", body_html),
    )
