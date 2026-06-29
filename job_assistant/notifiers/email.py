from __future__ import annotations

import smtplib
from email.message import EmailMessage

from job_assistant.config import EmailConfig
from job_assistant.models import JobListing
from job_assistant.notifiers.base import Notifier


class EmailNotifier(Notifier):
    def __init__(self, config: EmailConfig) -> None:
        required = [
            config.smtp_host,
            config.smtp_username,
            config.smtp_password,
            config.from_email,
            config.to_email,
        ]
        if not all(required):
            raise ValueError("Email notifier requires SMTP host, credentials, and addresses.")
        self.config = config

    def send(self, job: JobListing, message: str) -> None:
        email = EmailMessage()
        email["Subject"] = f"New job: {job.title} ({job.source_board})"
        email["From"] = self.config.from_email
        email["To"] = self.config.to_email
        email.set_content(message)

        with smtplib.SMTP(self.config.smtp_host, self.config.smtp_port, timeout=30) as smtp:
            if self.config.use_tls:
                smtp.starttls()
            smtp.login(self.config.smtp_username, self.config.smtp_password)
            smtp.send_message(email)
