from __future__ import annotations

import re
import time
import urllib.parse
from html import unescape

import requests

from job_assistant.config import SourceConfig
from job_assistant.models import JobListing
from job_assistant.sources.base import JobSource

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

COUNTRY_GEO: dict[str, tuple[str, str, str]] = {
    "Canada": ("Canada", "101174742", "ca"),
    "USA": ("United States", "103644278", "us"),
    "United States": ("United States", "103644278", "us"),
}

SEARCH_URL = (
    "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
)


class LinkedInSource(JobSource):
    source_board = "linkedin.com"

    def __init__(
        self,
        source_config: SourceConfig,
        fetch_descriptions: bool = True,
        max_pages: int = 5,
        delay_seconds: float = 0.3,
        max_post_age_days: int = 7,
    ) -> None:
        self.source_config = source_config
        self.query = source_config.query.strip()
        self.fetch_descriptions = fetch_descriptions
        self.max_pages = max(1, min(max_pages, 10))
        self.delay_seconds = delay_seconds
        days = max(1, max_post_age_days)
        self.f_tpr = f"r{days * 86400}"

        if not self.query:
            raise ValueError("linkedin source requires a query.")

        location_key = source_config.location.strip() or "Canada"
        geo = COUNTRY_GEO.get(location_key)
        if geo is None:
            self.location = location_key
            self.geo_id = source_config.geo_id.strip()
            self.country_code = source_config.country_code.strip() or "ca"
        else:
            self.location, default_geo, default_cc = geo
            self.geo_id = source_config.geo_id.strip() or default_geo
            self.country_code = source_config.country_code.strip() or default_cc

        if not self.geo_id:
            raise ValueError(f"linkedin source needs geo_id for location: {location_key}")

    @property
    def board_search_url(self) -> str:
        params = urllib.parse.urlencode(
            {
                "keywords": self.query,
                "location": self.location,
                "geoId": self.geo_id,
                "f_TPR": self.f_tpr,
            }
        )
        return f"https://www.linkedin.com/jobs/search/?{params}"

    def _session(self) -> requests.Session:
        session = requests.Session()
        session.headers.update(
            {
                "User-Agent": USER_AGENT,
                "Accept-Language": "en-US,en;q=0.9",
            }
        )
        return session

    def _fetch_page(self, session: requests.Session, start: int) -> str:
        params = {
            "keywords": self.query,
            "location": self.location,
            "geoId": self.geo_id,
            "f_TPR": self.f_tpr,
            "start": str(start),
        }
        response = session.get(SEARCH_URL, params=params, timeout=60)
        response.raise_for_status()
        return response.text

    def _parse_cards(self, html: str) -> list[dict[str, str]]:
        cards: list[dict[str, str]] = []
        for block in re.split(r"<li>", html):
            if "base-search-card__title" not in block:
                continue

            title_match = re.search(
                r'class="base-search-card__title[^"]*">\s*([^<]+)',
                block,
                re.S,
            )
            company_match = re.search(
                r'class="base-search-card__subtitle[^"]*">\s*<a[^>]*>\s*([^<]+)',
                block,
                re.S,
            )
            location_match = re.search(
                r'class="job-search-card__location[^"]*">\s*([^<]+)',
                block,
                re.S,
            )
            link_match = re.search(
                r'base-card__full-link[^>]*href="([^"]+)"',
                block,
            )
            urn_match = re.search(r'data-entity-urn="([^"]+)"', block)
            date_match = re.search(r'<time[^>]*datetime="([^"]+)"', block)

            if not title_match or not urn_match:
                continue

            job_id = urn_match.group(1).split(":")[-1]
            listing_url = unescape(link_match.group(1)) if link_match else ""
            cards.append(
                {
                    "job_id": job_id,
                    "title": unescape(title_match.group(1)).strip(),
                    "company": unescape(company_match.group(1)).strip()
                    if company_match
                    else "",
                    "location": unescape(location_match.group(1)).strip()
                    if location_match
                    else "",
                    "listing_url": listing_url,
                    "posted_date": date_match.group(1) if date_match else "",
                }
            )
        return cards

    def _fetch_description(self, session: requests.Session, listing_url: str) -> str:
        if not listing_url:
            return ""
        time.sleep(self.delay_seconds)
        response = session.get(listing_url, timeout=60)
        if not response.ok:
            return ""
        for pattern in (
            r"show-more-less-html__markup[^\"]*\"[^>]*>(.*?)</div>",
            r"description__text[^>]*>(.*?)</div>",
        ):
            match = re.search(pattern, response.text, re.S)
            if not match:
                continue
            text = re.sub(r"<[^>]+>", " ", match.group(1))
            return unescape(re.sub(r"\s+", " ", text).strip())
        return ""

    def fetch(
        self,
        search_name: str,
        seen_keys: set[str] | None = None,
    ) -> list[JobListing]:
        session = self._session()
        seen = seen_keys or set()
        listings: list[JobListing] = []
        seen_ids: set[str] = set()

        for page in range(self.max_pages):
            html = self._fetch_page(session, page * 10)
            cards = self._parse_cards(html)
            if not cards:
                break

            for card in cards:
                job_id = card["job_id"]
                if job_id in seen_ids:
                    continue
                seen_ids.add(job_id)

                dedupe_key = f"{self.source_board}:{job_id}"
                description = ""
                if self.fetch_descriptions and dedupe_key not in seen:
                    description = self._fetch_description(session, card["listing_url"])

                listings.append(
                    JobListing(
                        source_board=self.source_board,
                        board_search_url=self.board_search_url,
                        job_id=job_id,
                        title=card["title"],
                        company=card["company"],
                        location=card["location"],
                        apply_url=card["listing_url"],
                        listing_url=card["listing_url"],
                        description=description,
                        posted_date=card["posted_date"],
                        search_name=search_name,
                    )
                )

            time.sleep(self.delay_seconds)

        return listings
