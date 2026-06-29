from __future__ import annotations

import re
from html import unescape

import requests

from job_assistant.config import SourceConfig
from job_assistant.models import JobListing
from job_assistant.sources.base import JobSource

API_URL = "https://www.arbeitnow.com/api/job-board-api"
BOARD_URL = "https://www.arbeitnow.com/"
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Safari/537.36"
)


def strip_html(value: str | None) -> str:
    if not value:
        return ""
    text = re.sub(r"<[^>]+>", " ", value)
    text = unescape(text)
    return re.sub(r"\s+", " ", text).strip()


class ArbeitnowSource(JobSource):
    source_board = "arbeitnow.com"

    def __init__(self, source_config: SourceConfig) -> None:
        self.source_config = source_config
        self.query = source_config.query.strip().lower()
        self.location = source_config.location.strip().lower()

    @property
    def board_search_url(self) -> str:
        return BOARD_URL

    def _matches_filters(self, job: dict) -> bool:
        haystack = " ".join(
            [
                str(job.get("title", "")),
                str(job.get("company_name", "")),
                str(job.get("description", "")),
                str(job.get("location", "")),
                " ".join(job.get("tags", []) or []),
            ]
        ).lower()

        if self.query and self.query not in haystack:
            query_terms = self.query.split()
            if not all(term in haystack for term in query_terms):
                return False

        if self.location:
            job_location = str(job.get("location", "")).lower()
            if self.location not in job_location:
                return False
        return True

    def fetch(
        self,
        search_name: str,
        seen_keys: set[str] | None = None,
    ) -> list[JobListing]:
        response = requests.get(
            API_URL,
            headers={"User-Agent": USER_AGENT},
            timeout=60,
        )
        response.raise_for_status()
        jobs = response.json().get("data", [])

        listings: list[JobListing] = []
        for job in jobs:
            if not self._matches_filters(job):
                continue

            title = str(job.get("title") or "Untitled role")
            job_url = str(job.get("url") or "")
            listings.append(
                JobListing(
                    source_board=self.source_board,
                    board_search_url=self.board_search_url,
                    job_id=str(job.get("slug") or title),
                    title=title,
                    company=str(job.get("company_name") or ""),
                    location=str(job.get("location") or ""),
                    apply_url=job_url,
                    listing_url=job_url,
                    description=strip_html(str(job.get("description") or "")),
                    workplace_type="Remote" if job.get("remote") else "Onsite",
                    employment_type=", ".join(job.get("job_types") or []),
                    posted_date=str(job.get("created_at") or ""),
                    search_name=search_name,
                )
            )
        return listings
