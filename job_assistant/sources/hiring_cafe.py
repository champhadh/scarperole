from __future__ import annotations

import json
import re
import time
import urllib.parse
import urllib.parse
from html import unescape
from typing import Any

import requests

from job_assistant.config import SourceConfig
from job_assistant.models import JobListing
from job_assistant.sources.base import JobSource

BASE_URL = "https://hiring.cafe"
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


def join_list(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return "; ".join(str(item) for item in value if item)
    return str(value)


def _format_number(value: Any) -> str:
    if value is None or value == "":
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _format_salary(processed: dict[str, Any]) -> str:
    currency = processed.get("listed_compensation_currency") or ""
    yearly_min = processed.get("yearly_min_compensation")
    yearly_max = processed.get("yearly_max_compensation")
    hourly_min = processed.get("hourly_min_compensation")
    hourly_max = processed.get("hourly_max_compensation")

    if yearly_min or yearly_max:
        low = _format_number(yearly_min)
        high = _format_number(yearly_max)
        if low and high:
            return f"{currency} {low}-{high} / year".strip()
        return f"{currency} {low or high} / year".strip()

    if hourly_min or hourly_max:
        low = _format_number(hourly_min)
        high = _format_number(hourly_max)
        if low and high:
            return f"{currency} {low}-{high} / hour".strip()
        return f"{currency} {low or high} / hour".strip()
    return ""


class HiringCafeSource(JobSource):
    source_board = "hiring.cafe"

    def __init__(
        self,
        source_config: SourceConfig,
        fetch_descriptions: bool = True,
        delay_seconds: float = 0.2,
    ) -> None:
        self.source_config = source_config
        self.fetch_descriptions = fetch_descriptions
        self.delay_seconds = delay_seconds
        self.search_url = source_config.url.strip()
        if not self.search_url:
            raise ValueError("hiring.cafe source requires a search URL.")

    def _make_session(self) -> requests.Session:
        session = requests.Session()
        session.headers.update(
            {
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/json",
                "Referer": self.search_url,
            }
        )
        return session

    def _extract_page_props(self, html: str) -> dict[str, Any]:
        match = re.search(
            r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>',
            html,
            re.S,
        )
        if not match:
            raise RuntimeError("Could not read job data from hiring.cafe.")
        data = json.loads(match.group(1))
        page_props = data["props"]["pageProps"]
        if page_props.get("ssrError"):
            raise RuntimeError(f"hiring.cafe search failed: {page_props['ssrError']}")
        return {"build_id": data["buildId"], "page_props": page_props}

    def _resolve_search(self, session: requests.Session) -> dict[str, Any]:
        last_error: Exception | None = None
        for attempt in range(3):
            try:
                response = session.get(self.search_url, timeout=60)
                response.raise_for_status()
                payload = self._extract_page_props(response.text)
                page_props = payload["page_props"]
                search_state = page_props.get("initialSearchState")
                if not isinstance(search_state, dict):
                    raise RuntimeError("Could not resolve hiring.cafe search filters.")
                return {
                    "search_state": search_state,
                    "build_id": payload["build_id"],
                    "listed_total": page_props.get("ssrTotalCount", 0),
                }
            except Exception as exc:
                last_error = exc
                if attempt < 2:
                    time.sleep(1.5 * (attempt + 1))
        raise RuntimeError(str(last_error))

    def _fetch_page(
        self,
        session: requests.Session,
        search_state: dict[str, Any],
        build_id: str,
        page: int,
    ) -> dict[str, Any]:
        encoded_state = urllib.parse.quote(
            json.dumps(search_state, separators=(",", ":"))
        )
        json_url = (
            f"{BASE_URL}/_next/data/{build_id}/index.json"
            f"?searchState={encoded_state}&page={page}"
        )
        response = session.get(
            json_url,
            headers={"x-nextjs-data": "1"},
            timeout=60,
        )
        if response.ok:
            return response.json()["pageProps"]

        html_url = f"{BASE_URL}/?searchState={encoded_state}&page={page}"
        for attempt in range(6):
            response = session.get(html_url, timeout=60)
            if response.status_code == 429:
                time.sleep(max(2, attempt * 3))
                continue
            response.raise_for_status()
            return self._extract_page_props(response.text)["page_props"]
        response.raise_for_status()
        return self._extract_page_props(response.text)["page_props"]

    def _fetch_all_hits(
        self,
        session: requests.Session,
        search_state: dict[str, Any],
        build_id: str,
    ) -> list[dict[str, Any]]:
        seen_ids: set[str] = set()
        hits: list[dict[str, Any]] = []
        page = 0

        while page < 100:
            if page > 0:
                time.sleep(self.delay_seconds)
            page_data = self._fetch_page(session, search_state, build_id, page)
            batch = page_data.get("ssrHits", [])
            for hit in batch:
                job_id = hit.get("id")
                if job_id and job_id not in seen_ids:
                    seen_ids.add(job_id)
                    hits.append(hit)
            if page_data.get("ssrIsLastPage", True) or not batch:
                break
            page += 1
        return hits

    def _fetch_description(self, session: requests.Session, object_id: str) -> str:
        time.sleep(self.delay_seconds)
        response = session.get(
            f"{BASE_URL}/api/job-description",
            params={"id": object_id},
            timeout=60,
        )
        if not response.ok:
            return ""
        job = response.json().get("job", {})
        description = job.get("job_information", {}).get("description", "")
        return strip_html(description)

    def _hit_to_listing(
        self,
        hit: dict[str, Any],
        description: str,
        search_name: str,
    ) -> JobListing:
        processed = hit.get("v5_processed_job_data", {})
        company = hit.get("enriched_company_data", {}) or {}
        job_info = hit.get("job_information", {})

        title = processed.get("core_job_title") or job_info.get("title", "Untitled role")
        company_name = processed.get("company_name") or company.get("name", "")
        requirements = processed.get("requirements_summary", "")
        tools = join_list(processed.get("technical_tools"))
        summary_parts = [part for part in [requirements, f"Tools: {tools}" if tools else ""] if part]
        fallback_description = "\n".join(summary_parts)

        requisition_id = hit.get("requisition_id", "")
        listing_url = (
            f"{BASE_URL}/job/{urllib.parse.quote(str(requisition_id), safe='')}"
            if requisition_id
            else ""
        )

        return JobListing(
            source_board=self.source_board,
            board_search_url=self.search_url,
            job_id=str(hit.get("id") or hit.get("objectID") or title),
            title=title,
            company=company_name,
            location=processed.get("formatted_workplace_location", ""),
            apply_url=hit.get("apply_url", ""),
            listing_url=listing_url,
            description=description or fallback_description,
            salary=_format_salary(processed),
            workplace_type=processed.get("workplace_type", ""),
            employment_type=join_list(processed.get("commitment")),
            posted_date=processed.get("estimated_publish_date", ""),
            search_name=search_name,
        )

    def fetch(
        self,
        search_name: str,
        seen_keys: set[str] | None = None,
    ) -> list[JobListing]:
        session = self._make_session()
        resolved = self._resolve_search(session)
        hits = self._fetch_all_hits(
            session,
            resolved["search_state"],
            resolved["build_id"],
        )

        seen = seen_keys or set()
        listings: list[JobListing] = []
        for hit in hits:
            object_id = hit.get("objectID") or hit.get("id", "")
            job_id = str(hit.get("id") or object_id or "")
            dedupe_key = f"{self.source_board}:{job_id}"
            description = ""

            if self.fetch_descriptions and object_id and dedupe_key not in seen:
                description = self._fetch_description(session, object_id)

            listings.append(self._hit_to_listing(hit, description, search_name))
        return listings
