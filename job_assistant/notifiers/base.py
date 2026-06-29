from __future__ import annotations

from abc import ABC, abstractmethod

from job_assistant.models import JobListing


class Notifier(ABC):
    @abstractmethod
    def send(self, job: JobListing, message: str) -> None:
        raise NotImplementedError

    def send_startup(self, message: str) -> None:
        self.send(
            JobListing(
                source_board="assistant",
                board_search_url="",
                job_id="startup",
                title="Job assistant started",
                company="",
                location="",
                apply_url="",
                description=message,
            ),
            message,
        )
