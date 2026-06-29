from __future__ import annotations

import html
import re
from dataclasses import dataclass
from datetime import datetime

from job_assistant.formatting import format_search_badge


@dataclass(frozen=True)
class JobListing:
    source_board: str
    board_search_url: str
    job_id: str
    title: str
    company: str
    location: str
    apply_url: str
    description: str
    listing_url: str = ""
    salary: str = ""
    workplace_type: str = ""
    employment_type: str = ""
    posted_date: str = ""
    search_name: str = ""
    country: str = ""
    role: str = ""
    recency: str = ""

    @property
    def dedupe_key(self) -> str:
        return f"{self.source_board}:{self.job_id}"

    def format_message(self) -> str:
        """Plain-text format (email fallback)."""
        return self.format_telegram_html(use_html=False)

    def format_telegram_html(self, description_limit: int = 900, use_html: bool = True) -> str:
        title = self._display(self.title, "Untitled role")
        company = self._display(self.company, "Unknown")
        location = self._short_location(self.location)
        posted = self._format_posted_date(self.posted_date)
        description = self._description_preview(self.description, description_limit)

        job_type = " · ".join(
            part for part in [self.workplace_type, self.employment_type] if part
        )

        badge = ""
        if self.country or self.role or self.recency:
            badge = format_search_badge(self.country, self.role, self.recency)

        if use_html:
            lines = []
            if badge:
                lines.extend([f"<b>{self._esc(badge)}</b>", ""])
            lines.extend(
                [
                    f"<b>{self._esc(title)}</b>",
                    "",
                    f"<b>Company</b>   {self._esc(company)}",
                ]
            )
            if location:
                lines.append(f"<b>Location</b>  {self._esc(location)}")
            if self.salary:
                lines.append(f"<b>Salary</b>    {self._esc(self.salary)}")
            if job_type:
                lines.append(f"<b>Type</b>      {self._esc(job_type)}")
            if posted:
                lines.append(f"<b>Posted</b>    {self._esc(posted)}")
            if self.search_name:
                lines.append(f"<b>Search</b>    {self._esc(self.search_name)}")

            lines.append("")
            lines.append("<b>Links</b>")
            view_url = self.listing_url or self.board_search_url
            if view_url:
                lines.append(
                    f'  <a href="{self._esc_attr(view_url)}">'
                    f"View on {self._esc(self.source_board)}</a>"
                )
            if self.apply_url and self.apply_url != view_url:
                lines.append(f'  <a href="{self._esc_attr(self.apply_url)}">Apply now</a>')

            lines.extend(["", "<b>About the role</b>", self._esc(description)])
            return "\n".join(lines)

        lines = []
        if badge:
            lines.extend([badge, ""])
        lines.extend(
            [
                title,
                "",
                f"Company:   {company}",
            ]
        )
        if location:
            lines.append(f"Location:  {location}")
        if self.salary:
            lines.append(f"Salary:    {self.salary}")
        if job_type:
            lines.append(f"Type:      {job_type}")
        if posted:
            lines.append(f"Posted:    {posted}")
        if self.search_name:
            lines.append(f"Search:    {self.search_name}")
        lines.extend(["", "Links"])
        view_url = self.listing_url or self.board_search_url
        if view_url:
            lines.append(f"  View: {view_url}")
        if self.apply_url and self.apply_url != view_url:
            lines.append(f"  Apply: {self.apply_url}")
        lines.extend(["", "About the role", description])
        return "\n".join(lines)

    @staticmethod
    def _esc(value: str) -> str:
        return html.escape(value, quote=False)

    @staticmethod
    def _esc_attr(value: str) -> str:
        return html.escape(value, quote=True)

    @staticmethod
    def _display(value: str, fallback: str) -> str:
        text = (value or "").strip()
        return text or fallback

    @staticmethod
    def _format_posted_date(value: str) -> str:
        if not value:
            return ""
        raw = value.strip()
        try:
            if raw.endswith("Z"):
                raw = raw[:-1] + "+00:00"
            dt = datetime.fromisoformat(raw)
            return dt.strftime("%b %d, %Y")
        except ValueError:
            return value

    @staticmethod
    def _short_location(value: str, max_len: int = 90) -> str:
        text = re.sub(r"\s+", " ", (value or "").strip())
        if not text:
            return ""
        if " or " in text:
            parts = [part.strip() for part in text.split(" or ") if part.strip()]
            if len(parts) > 2:
                return f"{parts[0]} · {parts[1]} · +{len(parts) - 2} more"
        if len(text) <= max_len:
            return text
        return text[: max_len - 3].rstrip() + "..."

    @staticmethod
    def _description_preview(value: str, limit: int) -> str:
        text = re.sub(r"\s+", " ", (value or "").strip())
        if not text:
            return "No description available."
        if len(text) <= limit:
            return text
        return text[: limit - 3].rstrip() + "..."
