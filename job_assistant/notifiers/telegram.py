from __future__ import annotations

import time

import requests

from job_assistant.config import TelegramConfig
from job_assistant.models import JobListing
from job_assistant.notifiers.base import Notifier

TELEGRAM_MESSAGE_LIMIT = 4096


class TelegramNotifier(Notifier):
    def __init__(
        self,
        config: TelegramConfig,
        description_limit: int = 900,
    ) -> None:
        if not config.bot_token or not config.chat_id:
            raise ValueError("Telegram requires bot_token and chat_id.")
        self.config = config
        self.description_limit = description_limit
        self.api_base = f"https://api.telegram.org/bot{config.bot_token}"

    def _post_message(self, text: str) -> None:
        chunks = self._split_message(text)
        for chunk in chunks:
            for attempt in range(6):
                response = requests.post(
                    f"{self.api_base}/sendMessage",
                    json={
                        "chat_id": self.config.chat_id,
                        "text": chunk,
                        "parse_mode": "HTML",
                        "disable_web_page_preview": True,
                    },
                    timeout=30,
                )
                if response.status_code == 429:
                    retry_after = int(response.headers.get("Retry-After", 3))
                    time.sleep(max(retry_after, 2))
                    continue
                response.raise_for_status()
                break
            else:
                response.raise_for_status()
            time.sleep(0.5)

    def _split_message(self, text: str) -> list[str]:
        if len(text) <= TELEGRAM_MESSAGE_LIMIT:
            return [text]

        chunks: list[str] = []
        current = ""
        for paragraph in text.split("\n"):
            candidate = f"{current}\n{paragraph}".strip() if current else paragraph
            if len(candidate) <= TELEGRAM_MESSAGE_LIMIT:
                current = candidate
                continue
            if current:
                chunks.append(current)
            while len(paragraph) > TELEGRAM_MESSAGE_LIMIT:
                chunks.append(paragraph[:TELEGRAM_MESSAGE_LIMIT])
                paragraph = paragraph[TELEGRAM_MESSAGE_LIMIT:]
            current = paragraph
        if current:
            chunks.append(current)
        return chunks

    def send(self, job: JobListing, message: str) -> None:
        formatted = job.format_telegram_html(description_limit=self.description_limit)
        self._post_message(formatted)
