from __future__ import annotations

import re
from html import unescape

import requests

from job_assistant.config import SourceConfig
from job_assistant.models import JobListing
from job_assistant.sources.base import JobSource

API_URL = "https://jsearch.p.rapidapi.com/search"
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

COUNTRY_CODES: dict[str, str] = {
    "Canada": "ca",
    "USA": "us",
    "United States": "us",
}


def _is_indeed_job(job: dict) -> bool:
    publisher = str(job.get("job_publisher", "")).lower()
    if "indeed" in publisher:
        return True

    links = [
        str(job.get("job_apply_link") or ""),
        str(job.get("job_google_link") or ""),
    ]
    for option in job.get("apply_options") or []:
        links.append(str(option.get("apply_link") or ""))
    return any("indeed.com" in link.lower() for link in links)


class IndeedSource(JobSource):
    """Indeed listings via JSearch (RapidAPI). Direct Indeed scraping is blocked."""

    source_board = "indeed.com"

    def __init__(
        self,
        source_config: SourceConfig,
        rapidapi_key: str = "",
        max_pages: int = 1,
        max_post_age_days: int = 7,
    ) -> None:
        self.source_config = source_config
        self.query = source_config.query.strip()
        self.location = source_config.location.strip()
        self.rapidapi_key = rapidapi_key.strip()
        self.max_pages = max(1, min(max_pages, 10))
        days = max(1, max_post_age_days)
        self.date_posted = "today" if days <= 1 else "week"
        self.fromage = str(days)

        if not self.query:
            raise ValueError("indeed source requires a query.")
        if not self.location:
            raise ValueError("indeed source requires a location.")

        self.country_code = (
            source_config.country_code.strip()
            or COUNTRY_CODES.get(self.location, "us")
        )

    @property
    def board_search_url(self) -> str:
        params = {
            "q": self.query,
            "l": self.location,
            "fromage": self.fromage,
        }
        domain = "ca" if self.country_code == "ca" else "www"
        query = "&".join(f"{key}={value}" for key, value in params.items())
        return f"https://{domain}.indeed.com/jobs?{query}"

    def fetch(
        self,
        search_name: str,
        seen_keys: set[str] | None = None,
    ) -> list[JobListing]:
        if not self.rapidapi_key:
            raise ValueError(
                "Indeed requires a JSearch RapidAPI key. "
                "Add rapidapi_key to config.yaml (free tier: "
                "https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch)."
            )

        response = requests.get(
            API_URL,
            params={
                "query": self.query,
                "page": "1",
                "num_pages": str(self.max_pages),
                "country": self.country_code,
                "date_posted": self.date_posted,
            },
            headers={
                "X-RapidAPI-Key": self.rapidapi_key,
                "X-RapidAPI-Host": "jsearch.p.rapidapi.com",
                "User-Agent": USER_AGENT,
            },
            timeout=60,
        )
        response.raise_for_status()
        payload = response.json()

        listings: list[JobListing] = []
        for job in payload.get("data", []):
            if not _is_indeed_job(job):
                continue

            job_id = str(job.get("job_id") or job.get("job_google_link") or "")
            if not job_id:
                continue

            location_parts = [
                str(job.get("job_city") or "").strip(),
                str(job.get("job_state") or "").strip(),
                str(job.get("job_country") or "").strip(),
            ]
            location = ", ".join(part for part in location_parts if part)

            apply_url = str(
                job.get("job_apply_link")
                or job.get("job_google_link")
                or ""
            )
            description = unescape(str(job.get("job_description") or ""))
            description = re.sub(r"<[^>]+>", " ", description)
            description = re.sub(r"\s+", " ", description).strip()

            workplace_type = ""
            if job.get("job_is_remote"):
                workplace_type = "Remote"

            listings.append(
                JobListing(
                    source_board=self.source_board,
                    board_search_url=self.board_search_url,
                    job_id=job_id,
                    title=str(job.get("job_title") or "Untitled role"),
                    company=str(job.get("employer_name") or ""),
                    location=location,
                    apply_url=apply_url,
                    listing_url=apply_url,
                    description=description,
                    workplace_type=workplace_type,
                    employment_type=str(job.get("job_employment_type") or ""),
                    posted_date=str(
                        job.get("job_posted_at_datetime_utc")
                        or job.get("job_posted_at_timestamp")
                        or ""
                    ),
                    search_name=search_name,
                )
            )
        return listings
