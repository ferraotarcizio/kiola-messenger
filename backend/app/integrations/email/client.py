"""Reusable transactional email sender (SMTP)."""

import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText


def send_email(to: list[str], subject: str, content: str) -> None:
    """Send a plain-text email to one or more recipients via SMTP."""
    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_username = os.getenv("SMTP_USERNAME")
    smtp_password = os.getenv("SMTP_PASSWORD")
    from_email = os.getenv("SMTP_FROM_EMAIL", "noreply@kiola.local")

    message = MIMEMultipart()
    message["From"] = from_email
    message["To"] = ", ".join(to)
    message["Subject"] = subject
    message.attach(MIMEText(content, "plain"))

    with smtplib.SMTP(smtp_host, smtp_port) as server:
        if smtp_username and smtp_password:
            server.starttls()
            server.login(smtp_username, smtp_password)
        server.sendmail(from_email, to, message.as_string())
