import logging
import smtplib
from email.mime.text import MIMEText
from config import settings

logger = logging.getLogger(__name__)


async def send_email(to_email: str, subject: str, text: str):
    if not settings.smtp_host:
        logger.info(f"[email] SMTP not configured. Would send to {to_email}: {subject}")
        return

    msg = MIMEText(text)
    msg["Subject"] = subject
    msg["From"] = f"{settings.smtp_from_name} <{settings.smtp_from_email}>"
    msg["To"] = to_email

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
            server.starttls()
            server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(msg)
        logger.info(f"[email] Sent to {to_email}: {subject}")
    except Exception as e:
        logger.warning(f"[email] Failed to send to {to_email}: {e}")
