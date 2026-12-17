"""
Enterprise Email Service for StudyOrbit AI.
Supports 'console' (local dev & testing) and live 'smtp' (Gmail App Passwords, STARTTLS/SSL, standard SMTP).
Generates responsive, accessible HTML and plain-text multipart emails.
"""

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any, Dict, List, Optional
from datetime import datetime

from app.core.config import get_settings
from app.core.logging import get_logger

settings = get_settings()
logger = get_logger("studyorbit.email")


def robust_smtp_login(server: smtplib.SMTP, user: str, password: str) -> None:
    """
    Safely authenticates against SMTP servers, including Gmail and Microsoft 365.
    If an auth method fails and the server terminates the TCP socket (which Gmail does
    upon receiving a 534 'App Password required' or 535 'BadCredentials' error),
    this helper ensures the real underlying SMTPAuthenticationError is preserved
    and raised rather than letting SMTPServerDisconnected mask the true root cause.
    """
    server.ehlo_or_helo_if_needed()
    if not server.has_extn("auth"):
        raise smtplib.SMTPNotSupportedError("SMTP AUTH extension not supported by server.")

    advertised = server.esmtp_features.get("auth", "").split()
    preferred = ["CRAM-MD5", "PLAIN", "LOGIN"]
    authlist = [a for a in preferred if a in advertised]
    if not authlist:
        raise smtplib.SMTPException("No suitable authentication method found.")

    server.user, server.password = user, password
    last_exception = None

    for authmethod in authlist:
        method_name = "auth_" + authmethod.lower().replace("-", "_")
        try:
            (code, resp) = server.auth(
                authmethod, getattr(server, method_name),
                initial_response_ok=True
            )
            if code in (235, 503):
                return
        except smtplib.SMTPAuthenticationError as e:
            last_exception = e
        except smtplib.SMTPServerDisconnected as e:
            if last_exception is not None:
                raise last_exception from e
            raise

    if last_exception is not None:
        raise last_exception
    raise smtplib.SMTPAuthenticationError(-1, b"Authentication failed")


class EmailService:
    """
    Unified Email Dispatcher for authentication, verification, and security alerts.
    """

    def __init__(self) -> None:
        # In-memory history for automated test inspection and monitoring
        self.sent_emails: List[Dict[str, Any]] = []
        self.last_error: Optional[str] = None
        self.last_status: Optional[str] = None

    def clear_sent_history(self) -> None:
        """Clears test dispatch history and diagnostic status."""
        self.sent_emails.clear()
        self.last_error = None
        self.last_status = None

    # --------------------------------------------------------------------------
    # Email HTML / Plaintext Template Generators
    # --------------------------------------------------------------------------

    def _render_base_html(
        self,
        headline: str,
        greeting: str,
        body_paragraphs: List[str],
        action_button_label: Optional[str] = None,
        action_button_url: Optional[str] = None,
        security_callout: Optional[str] = None,
        footer_note: Optional[str] = None,
    ) -> str:
        """
        Renders a responsive, modern HTML email template matching StudyOrbit branding.
        """
        paragraphs_html = "".join(
            f'<p style="margin: 0 0 16px 0; font-size: 15px; line-height: 1.6; color: #334155;">{p}</p>'
            for p in body_paragraphs
        )

        button_html = ""
        if action_button_label and action_button_url:
            button_html = f"""
            <div style="margin: 28px 0; text-align: center;">
              <a href="{action_button_url}"
                 style="background: linear-gradient(135deg, #6366F1 0%, #8B5CF6 100%);
                        color: #ffffff;
                        display: inline-block;
                        padding: 14px 32px;
                        font-size: 15px;
                        font-weight: 600;
                        text-decoration: none;
                        border-radius: 8px;
                        box-shadow: 0 4px 12px rgba(99, 102, 241, 0.25);
                        letter-spacing: 0.2px;">
                {action_button_label}
              </a>
            </div>
            <p style="margin: 0 0 16px 0; font-size: 12px; color: #64748B; text-align: center;">
              Or paste this URL into your browser:<br>
              <a href="{action_button_url}" style="color: #6366F1; word-break: break-all; font-size: 12px;">{action_button_url}</a>
            </p>
            """

        security_html = ""
        if security_callout:
            security_html = f"""
            <div style="margin: 24px 0 16px 0; padding: 14px 18px; background-color: #F8FAFC; border-left: 4px solid #6366F1; border-radius: 4px;">
              <p style="margin: 0; font-size: 13px; line-height: 1.5; color: #475569;">
                <strong>Security Notice:</strong> {security_callout}
              </p>
            </div>
            """

        footer_text = footer_note or "This is an automated notification from StudyOrbit AI. Please do not reply directly to this email."

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{headline}</title>
</head>
<body style="margin: 0; padding: 0; background-color: #F1F5F9; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; color: #0F172A;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background-color: #F1F5F9; padding: 32px 12px;">
    <tr>
      <td align="center">
        <!-- Main Container -->
        <table role="presentation" width="100%" style="max-width: 580px; background-color: #ffffff; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 20px rgba(0, 0, 0, 0.06); border: 1px solid #E2E8F0;">
          <!-- Header Banner -->
          <tr>
            <td style="background: linear-gradient(135deg, #4F46E5 0%, #7C3AED 100%); padding: 32px 36px; text-align: center;">
              <h1 style="margin: 0; font-size: 24px; font-weight: 700; color: #ffffff; letter-spacing: -0.5px;">
                StudyOrbit AI
              </h1>
              <p style="margin: 6px 0 0 0; font-size: 13px; color: #E0E7FF; font-weight: 500; letter-spacing: 0.5px;">
                MULTI-AGENT AI STUDY PLANNER (MAAS)
              </p>
            </td>
          </tr>
          <!-- Content Body -->
          <tr>
            <td style="padding: 36px 36px 28px 36px;">
              <h2 style="margin: 0 0 20px 0; font-size: 20px; font-weight: 600; color: #0F172A;">
                {headline}
              </h2>
              <p style="margin: 0 0 16px 0; font-size: 15px; font-weight: 600; color: #1E293B;">
                {greeting}
              </p>
              {paragraphs_html}
              {button_html}
              {security_html}
            </td>
          </tr>
          <!-- Footer -->
          <tr>
            <td style="padding: 20px 36px 28px 36px; background-color: #F8FAFC; border-top: 1px solid #E2E8F0; text-align: center;">
              <p style="margin: 0 0 8px 0; font-size: 12px; color: #94A3B8;">
                {footer_text}
              </p>
              <p style="margin: 0; font-size: 11px; color: #CBD5E1;">
                &copy; {datetime.utcnow().year} StudyOrbit AI. All rights reserved. Secure Autonomous Academic Intelligence.
              </p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""

    # --------------------------------------------------------------------------
    # High-level Dispatch Methods
    # --------------------------------------------------------------------------

    def send_verification_email(
        self,
        to_email: str,
        user_name: str,
        verification_token: str,
        role: str = "student",
        base_url: Optional[str] = None,
    ) -> bool:
        """
        Dispatches an email verification link to a newly registered student or provisioned administrator.
        """
        frontend_url = base_url or settings.FRONTEND_URL
        verify_url = f"{frontend_url}/#/verify-email?token={verification_token}"

        if role == "admin":
            subject = "StudyOrbit AI – Administrator Account Verification"
            headline = "Verify Your Administrator Account"
            paragraphs = [
                f"You have been provisioned as a System Administrator for <strong>StudyOrbit AI</strong>.",
                "To activate administrative governance, inspect analytics, and monitor AI agent clusters, please verify your email address below.",
            ]
            action_label = "Verify Administrator Access"
            security_callout = (
                f"This verification link is single-use and will expire in "
                f"{settings.EMAIL_VERIFICATION_EXPIRY_HOURS} hours. If you did not request administrator access, "
                f"please alert your platform lead immediately."
            )
        else:
            subject = "StudyOrbit AI – Please Verify Your Student Email"
            headline = "Welcome to StudyOrbit AI!"
            paragraphs = [
                "Thank you for joining <strong>StudyOrbit AI</strong>, your autonomous multi-agent academic study companion.",
                "Please verify your email address to activate your account and start generating your personalized AI study schedule.",
            ]
            action_label = "Verify My Email Address"
            security_callout = (
                f"This verification link is single-use and expires in "
                f"{settings.EMAIL_VERIFICATION_EXPIRY_HOURS} hours. If you did not create a StudyOrbit account, "
                f"you can safely ignore this email."
            )

        text_content = (
            f"Hello {user_name},\n\n"
            f"{headline}\n\n"
            + "\n\n".join(
                p.replace("<strong>", "").replace("</strong>", "") for p in paragraphs
            )
            + f"\n\nClick the link below to verify your email address:\n{verify_url}\n\n"
            f"Note: This single-use link expires in {settings.EMAIL_VERIFICATION_EXPIRY_HOURS} hours.\n\n"
            f"— StudyOrbit AI Security Team"
        )

        html_content = self._render_base_html(
            headline=headline,
            greeting=f"Hello {user_name},",
            body_paragraphs=paragraphs,
            action_button_label=action_label,
            action_button_url=verify_url,
            security_callout=security_callout,
        )

        return self._dispatch(
            to_email=to_email,
            subject=subject,
            text_content=text_content,
            html_content=html_content,
            metadata={
                "purpose": "email_verification",
                "token": verification_token,
                "role": role,
            },
        )

    def send_verification_success_email(
        self,
        to_email: str,
        user_name: str,
        role: str = "student",
        base_url: Optional[str] = None,
    ) -> bool:
        """
        Dispatches a security confirmation after email verification completes.
        """
        frontend_url = base_url or settings.FRONTEND_URL
        login_url = f"{frontend_url}/#/login"

        subject = "StudyOrbit AI – Email Address Verified Successfully"
        headline = "Account Activated"
        paragraphs = [
            "Your email address has been successfully verified! Your StudyOrbit AI account is now active and in good standing.",
            "You may now sign in to configure your academic calendar, define exam dates, and unlock AI-powered study schedules.",
        ]

        text_content = (
            f"Hello {user_name},\n\n"
            f"Your email address ({to_email}) has been successfully verified on StudyOrbit AI.\n"
            f"You can now sign in at: {login_url}\n\n"
            f"— StudyOrbit AI Security Team"
        )

        html_content = self._render_base_html(
            headline=headline,
            greeting=f"Hello {user_name},",
            body_paragraphs=paragraphs,
            action_button_label="Sign In to StudyOrbit",
            action_button_url=login_url,
            security_callout="If you did not perform this email verification, contact platform security immediately.",
        )

        return self._dispatch(
            to_email=to_email,
            subject=subject,
            text_content=text_content,
            html_content=html_content,
            metadata={"purpose": "verification_success", "role": role},
        )

    def send_password_reset_email(
        self,
        to_email: str,
        user_name: str,
        reset_token: str,
        base_url: Optional[str] = None,
    ) -> bool:
        """
        Dispatches a secure password reset link to the user's email.
        """
        frontend_url = base_url or settings.FRONTEND_URL
        reset_link = f"{frontend_url}/#/login?reset_token={reset_token}&email={to_email}"

        subject = "StudyOrbit AI – Password Reset Request"
        headline = "Password Reset Request"
        paragraphs = [
            "We received a request to reset your StudyOrbit AI account password.",
            f"Click the button below to configure your new password. This link is valid for <strong>{settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES} minutes</strong>.",
        ]
        action_label = "Reset My Password"
        security_callout = (
            f"This link is single-use and expires in {settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES} minutes. "
            f"If you did not request a password reset, please ignore this email. Your existing password remains secure."
        )

        text_content = (
            f"Hello {user_name},\n\n"
            f"We received a request to reset your StudyOrbit AI account password.\n"
            f"Click the link below to configure your new password (valid for {settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES} minutes):\n\n"
            f"  {reset_link}\n\n"
            f"If you did not request this password reset, please ignore this email.\n"
            f"Your account remains secure.\n\n"
            f"— StudyOrbit AI Security Team"
        )

        html_content = self._render_base_html(
            headline=headline,
            greeting=f"Hello {user_name},",
            body_paragraphs=paragraphs,
            action_button_label=action_label,
            action_button_url=reset_link,
            security_callout=security_callout,
        )

        return self._dispatch(
            to_email=to_email,
            subject=subject,
            text_content=text_content,
            html_content=html_content,
            metadata={"purpose": "password_reset", "token": reset_token},
        )

    # --------------------------------------------------------------------------
    # Core Dispatcher Implementation
    # --------------------------------------------------------------------------

    def _dispatch(
        self,
        to_email: str,
        subject: str,
        text_content: str,
        html_content: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """
        Dispatches email via configured provider ('console' or 'smtp').
        Records dispatch in `self.sent_emails` for verification and tests.
        """
        record = {
            "to": to_email,
            "subject": subject,
            "text": text_content,
            "html": html_content,
            "metadata": metadata or {},
            "timestamp": datetime.utcnow().isoformat(),
        }
        self.sent_emails.append(record)

        # 1. Live SMTP Delivery takes precedence if provider is configured as 'smtp'
        if settings.EMAIL_PROVIDER == "smtp":
            return self._send_smtp(to_email, subject, text_content, html_content)

        # 2. Console / Dev Simulation (only when EMAIL_PROVIDER is 'console' or unset in dev)
        elif settings.EMAIL_PROVIDER == "console" or settings.ENVIRONMENT == "development":
            logger.info(f"[EMAIL DISPATCH: CONSOLE] To: {to_email} | Subject: '{subject}'")
            print("\n" + "=" * 70, flush=True)
            print(f"📧 [DEV EMAIL SIMULATOR] To: {to_email}", flush=True)
            print(f"Subject: {subject}", flush=True)
            print("-" * 70, flush=True)
            print(text_content, flush=True)
            print("=" * 70 + "\n", flush=True)
            self.last_status = f"Simulated delivery to console for {to_email}"
            self.last_error = None
            return True

        err_msg = f"Unrecognized email provider: {settings.EMAIL_PROVIDER}"
        logger.warning(err_msg)
        self.last_error = err_msg
        return False

    def _send_smtp(
        self,
        to_email: str,
        subject: str,
        text_content: str,
        html_content: str,
    ) -> bool:
        """
        Sends multipart email via live SMTP server (e.g., Gmail, SendGrid, Amazon SES, or custom).
        Includes detailed diagnostic logging and error classification for authentication errors.
        """
        host = settings.SMTP_HOST or "localhost"
        port = settings.SMTP_PORT
        username = settings.effective_smtp_username
        password = settings.SMTP_PASSWORD
        timeout = settings.SMTP_TIMEOUT_SECONDS
        from_email = settings.effective_from_email

        # Safe masked credentials for diagnostic logging
        masked_pass = f"[{len(password)} chars: {'*' * min(len(password), 6)}...]" if password else "[None]"
        logger.info(
            f"[SMTP DISPATCH] Attempting delivery to {to_email} via {host}:{port} "
            f"(From: {from_email}, User: {username or '[anonymous]'}, Pass: {masked_pass}, "
            f"SSL: {settings.SMTP_SSL}, STARTTLS: {settings.SMTP_STARTTLS})"
        )

        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = f"{settings.EMAILS_FROM_NAME} <{from_email}>"
            msg["To"] = to_email

            part1 = MIMEText(text_content, "plain", "utf-8")
            part2 = MIMEText(html_content, "html", "utf-8")
            msg.attach(part1)
            msg.attach(part2)

            if settings.SMTP_SSL:
                # SSL Direct (typically port 465)
                with smtplib.SMTP_SSL(host, port, timeout=timeout) as server:
                    server.ehlo()
                    if username and password:
                        robust_smtp_login(server, username, password)
                    server.send_message(msg)
            else:
                # Standard SMTP / STARTTLS (typically port 587 or 25)
                with smtplib.SMTP(host, port, timeout=timeout) as server:
                    server.ehlo()
                    if settings.SMTP_STARTTLS:
                        server.starttls()
                        server.ehlo()
                    if username and password:
                        robust_smtp_login(server, username, password)
                    server.send_message(msg)

            success_msg = f"Message accepted by SMTP server {host}:{port} for {to_email}"
            logger.info(f"[SMTP SUCCESS] {success_msg}")
            self.last_status = success_msg
            self.last_error = None
            return True

        except smtplib.SMTPAuthenticationError as e:
            raw_err = e.smtp_error.decode("utf-8", errors="replace") if isinstance(e.smtp_error, bytes) else str(e.smtp_error)
            err_msg = f"SMTP Authentication Failed (Code {e.smtp_code}): {raw_err}"

            # Classify Google-specific authentication issues
            if e.smtp_code == 534 or "Application-specific password required" in raw_err or "InvalidSecondFactor" in raw_err:
                err_msg += (
                    " -> GOOGLE ERROR 534: Google requires a 16-character App Password when 2-Step Verification is active. "
                    "Generate one at https://myaccount.google.com/apppasswords and update SMTP_PASSWORD in .env."
                )
            elif e.smtp_code == 535 or "BadCredentials" in raw_err:
                err_msg += (
                    " -> GOOGLE ERROR 535: Invalid credentials. Check that SMTP_USER is your full Gmail address "
                    "and SMTP_PASSWORD is your exact 16-character Google App Password (without spaces)."
                )

            logger.error(f"[SMTP AUTH ERROR] {err_msg}")
            self.last_error = err_msg
            return False

        except (smtplib.SMTPConnectError, ConnectionRefusedError, TimeoutError, OSError) as e:
            err_msg = f"SMTP Connection Failed to {host}:{port}: {e}"
            logger.error(f"[SMTP CONNECTION ERROR] {err_msg}")
            self.last_error = err_msg
            return False

        except smtplib.SMTPException as e:
            err_msg = f"SMTP Protocol Error: {e}"
            logger.error(f"[SMTP PROTOCOL ERROR] {err_msg}")
            self.last_error = err_msg
            return False

        except Exception as e:
            err_msg = f"Unexpected error during SMTP dispatch to {to_email}: {e}"
            logger.error(f"[SMTP UNEXPECTED ERROR] {err_msg}")
            self.last_error = err_msg
            return False


email_service = EmailService()
