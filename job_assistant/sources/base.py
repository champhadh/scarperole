from __future__ import annotations

from abc import ABC, abstractmethod

from job_assistant.models import JobListing


class JobSource(ABC):
    source_board: str

    @abstractmethod
    def fetch(self, search_name: str, seen_keys: set[str] | None = None) -> list[JobListing]:
        raise NotImplementedError
