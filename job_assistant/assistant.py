from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import replace
from datetime import datetime, timedelta, timezone

from job_assistant.config import AssistantConfig, SearchConfig, SourceConfig, load_catalog_searches
from job_assistant.dates import classify_recency
from job_assistant.job_filters import passes_job_filters
from job_assistant.location_filters import location_matches_country
from job_assistant.models import JobListing
from job_assistant.notifiers.base import Notifier
from job_assistant.notifiers.email import EmailNotifier
from job_assistant.notifiers.telegram import TelegramNotifier
from job_assistant.sources.base import JobSource
from job_assistant.sources.arbeitnow import ArbeitnowSource
from job_assistant.sources.hiring_cafe import HiringCafeSource
from job_assistant.sources.indeed import IndeedSource
from job_assistant.sources.linkedin import LinkedInSource
from job_assistant.store import JobStore


class JobAssistant:
    def __init__(self, config: AssistantConfig) -> None:
        self.config = config
        self.store = JobStore(config.database_path)
        self.notifiers = self._build_notifiers()
        self.first_run = self.store.count_seen() == 0
        if config.use_role_catalog:
            self._catalog_searches = load_catalog_searches(config)
            print(
                f"Role catalog loaded: {len(self._catalog_searches)} searches "
                f"({config.searches_per_scan} per scan batch)"
            )
            rotation = int(self.store.get_meta("search_rotation_index") or 0)
            if rotation >= len(self._catalog_searches):
                self.store.set_meta("search_rotation_index", "0")
        else:
            self._catalog_searches = []

    def _build_notifiers(self) -> list[Notifier]:
        notifiers: list[Notifier] = []
        if self.config.telegram.enabled:
            notifiers.append(
                TelegramNotifier(
                    self.config.telegram,
                    description_limit=self.config.telegram_description_chars,
                )
            )
        if self.config.email.enabled:
            notifiers.append(EmailNotifier(self.config.email))
        if not notifiers:
            raise ValueError(
                "Enable at least one notifier in config.yaml (telegram or email)."
            )
        return notifiers

    def _build_source(self, source_config: SourceConfig) -> JobSource:
        if source_config.type == "hiring_cafe":
            return HiringCafeSource(
                source_config,
                fetch_descriptions=self.config.fetch_full_descriptions,
            )
        if source_config.type == "arbeitnow":
            return ArbeitnowSource(source_config)
        if source_config.type == "linkedin":
            return LinkedInSource(
                source_config,
                fetch_descriptions=self.config.fetch_full_descriptions,
                max_post_age_days=self.config.max_post_age_days,
            )
        if source_config.type == "indeed":
            return IndeedSource(
                source_config,
                rapidapi_key=self.config.rapidapi_key,
                max_post_age_days=self.config.max_post_age_days,
            )
        raise ValueError(f"Unsupported source type: {source_config.type}")

    def _trim_description(self, description: str) -> str:
        limit = self.config.description_max_chars
        if len(description) <= limit:
            return description
        return description[: limit - 3].rstrip() + "..."

    def _prepare_message(self, job: JobListing) -> str:
        trimmed = JobListing(
            source_board=job.source_board,
            board_search_url=job.board_search_url,
            job_id=job.job_id,
            title=job.title,
            company=job.company,
            location=job.location,
            apply_url=job.apply_url,
            listing_url=job.listing_url,
            description=self._trim_description(job.description),
            salary=job.salary,
            workplace_type=job.workplace_type,
            employment_type=job.employment_type,
            posted_date=job.posted_date,
            search_name=job.search_name,
            country=job.country,
            role=job.role,
            recency=job.recency,
        )
        return trimmed.format_telegram_html(
            description_limit=self.config.telegram_description_chars,
            use_html=False,
        )

    def _notify(self, job: JobListing) -> None:
        message = self._prepare_message(job)
        for notifier in self.notifiers:
            notifier.send(job, message)
        if self.config.message_delay_seconds > 0:
            time.sleep(self.config.message_delay_seconds)

    def _process_job(self, job: JobListing) -> str:
        if self.store.is_seen(job.dedupe_key):
            return "seen"

        should_notify = self.config.notify_on_first_run or not self.first_run
        if should_notify:
            self._notify(job)
            self.store.mark_seen(
                job.dedupe_key,
                job.source_board,
                job.job_id,
                job.title,
                notified=True,
            )
            return "notified"

        self.store.mark_seen(
            job.dedupe_key,
            job.source_board,
            job.job_id,
            job.title,
            notified=False,
        )
        return "seeded"

    def _poll_interval_seconds(self) -> int:
        if self.config.poll_interval_seconds > 0:
            return self.config.poll_interval_seconds
        return 0

    def _should_poll_indeed(self) -> bool:
        hours = self.config.indeed_poll_hours
        if hours <= 0:
            return True

        last_poll = self.store.get_meta("last_indeed_poll")
        if not last_poll:
            return True

        try:
            polled_at = datetime.fromisoformat(last_poll)
            if polled_at.tzinfo is None:
                polled_at = polled_at.replace(tzinfo=timezone.utc)
            elapsed = datetime.now(timezone.utc) - polled_at.astimezone(timezone.utc)
            return elapsed >= timedelta(hours=hours)
        except ValueError:
            return True

    def _indeed_poll_wait_message(self) -> str:
        last_poll = self.store.get_meta("last_indeed_poll")
        if not last_poll:
            return "Indeed checked once per day to stay within free API limits."

        try:
            polled_at = datetime.fromisoformat(last_poll)
            if polled_at.tzinfo is None:
                polled_at = polled_at.replace(tzinfo=timezone.utc)
            next_poll = polled_at + timedelta(hours=self.config.indeed_poll_hours)
            remaining = next_poll - datetime.now(timezone.utc)
            hours_left = max(0, int(remaining.total_seconds() // 3600))
            minutes_left = max(0, int((remaining.total_seconds() % 3600) // 60))
            return (
                f"Indeed next check in ~{hours_left}h {minutes_left}m "
                f"(once every {self.config.indeed_poll_hours}h)."
            )
        except ValueError:
            return "Indeed checked once per day to stay within free API limits."

    def _all_searches(self) -> list[SearchConfig]:
        if self.config.use_role_catalog:
            return self._catalog_searches
        return self.config.searches

    def _search_batch(self) -> list[SearchConfig]:
        all_searches = self._all_searches()
        if not self.config.use_role_catalog:
            return all_searches

        total = len(all_searches)
        batch_size = self.config.searches_per_scan
        if batch_size <= 0 or batch_size >= total:
            print(f"Full scan: all {total} role searches (Canada)")
            return all_searches

        start = int(self.store.get_meta("search_rotation_index") or 0)
        batch = [all_searches[(start + offset) % total] for offset in range(batch_size)]
        next_index = (start + batch_size) % total
        self.store.set_meta("search_rotation_index", str(next_index))
        print(
            f"Scan batch: {len(batch)} of {total} searches "
            f"(rotation {start}→{next_index})"
        )
        return batch

    def _active_sources(
        self,
        search: SearchConfig,
        *,
        poll_indeed: bool,
        indeed_key_skipped: list[bool],
        indeed_poll_skipped: list[bool],
    ) -> list[tuple[SourceConfig, str]]:
        active: list[tuple[SourceConfig, str]] = []
        for source_config in search.sources:
            source_name = source_config.name or source_config.type
            if source_config.type == "indeed":
                if not self.config.rapidapi_key:
                    if not indeed_key_skipped[0]:
                        print(
                            "  Skipping Indeed (set rapidapi_key in config.yaml — "
                            "free JSearch tier on RapidAPI)."
                        )
                        indeed_key_skipped[0] = True
                    continue
                if not poll_indeed:
                    if not indeed_poll_skipped[0]:
                        print(f"  {self._indeed_poll_wait_message()}")
                        indeed_poll_skipped[0] = True
                    continue
            active.append((source_config, source_name))
        return active

    def _fetch_source_jobs(
        self,
        source_config: SourceConfig,
        search_name: str,
        seen_keys: set[str],
    ) -> tuple[SourceConfig, list[JobListing]]:
        source = self._build_source(source_config)
        jobs = source.fetch(search_name, seen_keys=seen_keys)
        return source_config, jobs

    def _process_fetched_jobs(
        self,
        jobs: list[JobListing],
        search: SearchConfig,
        stats: dict[str, int],
        seen_keys: set[str],
    ) -> None:
        for job in jobs:
            job = replace(job, country=search.country, role=search.role)
            recency = classify_recency(
                job.posted_date, self.config.max_post_age_days
            )
            if recency is None:
                stats["filtered"] += 1
                continue
            job = replace(job, recency=recency)
            if self.config.restrict_to_search_country and search.country:
                if not location_matches_country(job.location, search.country):
                    stats["location_filtered"] += 1
                    continue
            if self.config.apply_job_filters:
                include, _reason = passes_job_filters(
                    job.title,
                    job.description,
                    require_entry_level_signal=self.config.require_entry_level_signal,
                    exclude_french_jobs=self.config.exclude_french_jobs,
                )
                if not include:
                    stats["excluded"] += 1
                    continue
            result = self._process_job(job)
            stats[result] += 1
            if result in ("notified", "seeded"):
                seen_keys.add(job.dedupe_key)
            if result == "notified":
                print(f"  Sent: {job.title} ({job.source_board})")

    def run_once(self) -> dict[str, int]:
        stats = {
            "fetched": 0,
            "notified": 0,
            "seeded": 0,
            "seen": 0,
            "filtered": 0,
            "excluded": 0,
            "location_filtered": 0,
            "errors": 0,
        }
        seen_keys = self.store.all_seen_keys()
        indeed_key_skipped = [False]
        indeed_poll_skipped = [False]
        indeed_ran = False
        poll_indeed = self._should_poll_indeed()
        searches = self._search_batch()

        for search in searches:
            print(f"\nChecking search: {search.name}")
            active_sources = self._active_sources(
                search,
                poll_indeed=poll_indeed,
                indeed_key_skipped=indeed_key_skipped,
                indeed_poll_skipped=indeed_poll_skipped,
            )
            if not active_sources:
                continue

            board_names = ", ".join(name for _, name in active_sources)
            print(f"  Fetching {len(active_sources)} boards in parallel: {board_names}")

            fetched_jobs: list[JobListing] = []
            workers = min(len(active_sources), 8)
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = {
                    pool.submit(
                        self._fetch_source_jobs,
                        source_config,
                        search.name,
                        seen_keys,
                    ): source_name
                    for source_config, source_name in active_sources
                }
                for future in as_completed(futures):
                    source_name = futures[future]
                    try:
                        source_config, jobs = future.result()
                        print(f"  Source: {source_name} → {len(jobs)} jobs")
                        if source_config.type == "indeed":
                            indeed_ran = True
                        fetched_jobs.extend(jobs)
                    except Exception as exc:
                        stats["errors"] += 1
                        print(f"  Error ({source_name}): {exc}")

            stats["fetched"] += len(fetched_jobs)
            self._process_fetched_jobs(fetched_jobs, search, stats, seen_keys)

            if self.config.search_delay_seconds > 0:
                time.sleep(self.config.search_delay_seconds)

        if indeed_ran:
            self.store.set_meta(
                "last_indeed_poll",
                datetime.now(timezone.utc).isoformat(),
            )

        if self.first_run and not self.config.notify_on_first_run:
            print(
                "\nFirst run complete. Existing jobs were saved without notifications."
            )
            print("New jobs found after this will be messaged to you.")
            self.first_run = False

        return stats

    def run_forever(self) -> None:
        if self.config.send_startup_message:
            poll_seconds = self._poll_interval_seconds()
            startup_message = (
                "Job assistant is running.\n"
                f"Searches: {', '.join(search.name for search in self.config.searches)}\n"
                f"Checks for new jobs every {poll_seconds} seconds."
            )
            for notifier in self.notifiers:
                notifier.send_startup(startup_message)

        while True:
            started = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            print(f"\n=== Scan started at {started} ===")
            stats = self.run_once()
            print(
                "Summary: "
                f"fetched={stats['fetched']} "
                f"notified={stats['notified']} "
                f"seeded={stats['seeded']} "
                f"seen={stats['seen']} "
                f"filtered={stats['filtered']} "
                f"excluded={stats['excluded']} "
                f"location_filtered={stats['location_filtered']} "
                f"errors={stats['errors']}"
            )
            poll_seconds = self._poll_interval_seconds()
            if poll_seconds > 0:
                print(
                    f"Waiting {poll_seconds} seconds until next check..."
                )
                time.sleep(poll_seconds)
            else:
                print("Starting next scan immediately...")
