from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class TelegramConfig:
    enabled: bool = False
    bot_token: str = ""
    chat_id: str = ""


@dataclass
class EmailConfig:
    enabled: bool = False
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    from_email: str = ""
    to_email: str = ""
    use_tls: bool = True


@dataclass
class SourceConfig:
    type: str
    name: str = ""
    url: str = ""
    query: str = ""
    location: str = ""
    country_domain: str = "ca"
    geo_id: str = ""
    country_code: str = ""


@dataclass
class SearchConfig:
    name: str
    country: str = ""
    role: str = ""
    category: str = ""
    sources: list[SourceConfig] = field(default_factory=list)


@dataclass
class AssistantConfig:
    poll_interval_minutes: int = 1
    poll_interval_seconds: int = 0
    message_delay_seconds: int = 0
    fetch_full_descriptions: bool = True
    description_max_chars: int = 3500
    notify_on_first_run: bool = False
    send_startup_message: bool = False
    telegram_description_chars: int = 900
    max_post_age_days: int = 7
    rapidapi_key: str = ""
    indeed_poll_hours: int = 24
    apply_job_filters: bool = True
    exclude_french_jobs: bool = True
    require_entry_level_signal: bool = False
    restrict_to_search_country: bool = True
    use_role_catalog: bool = False
    catalog_countries: list[str] = field(default_factory=lambda: ["Canada"])
    catalog_categories: list[str] = field(default_factory=list)
    max_titles_per_category: int = 0
    searches_per_scan: int = 20
    source_delay_seconds: int = 3
    search_delay_seconds: int = 2
    database_path: str = "data/seen_jobs.db"
    searches: list[SearchConfig] = field(default_factory=list)
    telegram: TelegramConfig = field(default_factory=TelegramConfig)
    email: EmailConfig = field(default_factory=EmailConfig)


def _expand_env(value: Any) -> Any:
    if isinstance(value, str):
        if value.startswith("${") and value.endswith("}"):
            env_name = value[2:-1]
            return os.environ.get(env_name, "")
        return os.path.expandvars(value)
    if isinstance(value, dict):
        return {key: _expand_env(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_expand_env(item) for item in value]
    return value


def load_config(path: str | Path) -> AssistantConfig:
    config_path = Path(path)
    if not config_path.exists():
        raise FileNotFoundError(
            f"Config not found: {config_path}. Copy config.example.yaml to config.yaml."
        )

    raw = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    raw = _expand_env(raw)

    searches: list[SearchConfig] = []
    for search in raw.get("searches", []):
        sources = [
            SourceConfig(
                type=source["type"],
                name=source.get("name", ""),
                url=source.get("url", ""),
                query=source.get("query", ""),
                location=source.get("location", ""),
                country_domain=source.get("country_domain", "ca"),
                geo_id=str(source.get("geo_id", "")),
                country_code=str(source.get("country_code", "")),
            )
            for source in search.get("sources", [])
        ]
        searches.append(
            SearchConfig(
                name=search["name"],
                country=str(search.get("country", "")),
                role=str(search.get("role", "")),
                category=str(search.get("category", "")),
                sources=sources,
            )
        )

    telegram_raw = raw.get("notifications", {}).get("telegram", {})
    email_raw = raw.get("notifications", {}).get("email", {})

    return AssistantConfig(
        poll_interval_minutes=int(raw.get("poll_interval_minutes", 1)),
        poll_interval_seconds=int(raw.get("poll_interval_seconds", 0)),
        message_delay_seconds=int(raw.get("message_delay_seconds", 0)),
        fetch_full_descriptions=bool(raw.get("fetch_full_descriptions", True)),
        description_max_chars=int(raw.get("description_max_chars", 3500)),
        notify_on_first_run=bool(raw.get("notify_on_first_run", False)),
        send_startup_message=bool(raw.get("send_startup_message", False)),
        telegram_description_chars=int(raw.get("telegram_description_chars", 900)),
        max_post_age_days=int(raw.get("max_post_age_days", 7)),
        rapidapi_key=str(raw.get("rapidapi_key", "")),
        indeed_poll_hours=int(raw.get("indeed_poll_hours", 24)),
        apply_job_filters=bool(raw.get("apply_job_filters", True)),
        exclude_french_jobs=bool(raw.get("exclude_french_jobs", True)),
        require_entry_level_signal=bool(raw.get("require_entry_level_signal", False)),
        restrict_to_search_country=bool(raw.get("restrict_to_search_country", True)),
        use_role_catalog=bool(raw.get("use_role_catalog", False)),
        catalog_countries=list(raw.get("catalog_countries", ["Canada"])),
        catalog_categories=list(raw.get("catalog_categories", [])),
        max_titles_per_category=int(raw.get("max_titles_per_category", 0)),
        searches_per_scan=int(raw.get("searches_per_scan", 20)),
        source_delay_seconds=int(raw.get("source_delay_seconds", 3)),
        search_delay_seconds=int(raw.get("search_delay_seconds", 2)),
        database_path=str(raw.get("database_path", "data/seen_jobs.db")),
        searches=searches,
        telegram=TelegramConfig(
            enabled=bool(telegram_raw.get("enabled", False)),
            bot_token=str(telegram_raw.get("bot_token", "")),
            chat_id=str(telegram_raw.get("chat_id", "")),
        ),
        email=EmailConfig(
            enabled=bool(email_raw.get("enabled", False)),
            smtp_host=str(email_raw.get("smtp_host", "")),
            smtp_port=int(email_raw.get("smtp_port", 587)),
            smtp_username=str(email_raw.get("smtp_username", "")),
            smtp_password=str(email_raw.get("smtp_password", "")),
            from_email=str(email_raw.get("from_email", "")),
            to_email=str(email_raw.get("to_email", "")),
            use_tls=bool(email_raw.get("use_tls", True)),
        ),
    )


def dict_to_search_config(entry: dict[str, Any]) -> SearchConfig:
    sources = [
        SourceConfig(
            type=source["type"],
            name=source.get("name", ""),
            url=source.get("url", ""),
            query=source.get("query", ""),
            location=source.get("location", ""),
            country_domain=source.get("country_domain", "ca"),
            geo_id=str(source.get("geo_id", "")),
            country_code=str(source.get("country_code", "")),
        )
        for source in entry.get("sources", [])
    ]
    return SearchConfig(
        name=entry["name"],
        country=str(entry.get("country", "")),
        role=str(entry.get("role", "")),
        category=str(entry.get("category", "")),
        sources=sources,
    )


def load_catalog_searches(config: AssistantConfig) -> list[SearchConfig]:
    from job_assistant.role_searches import MAIN_ROLE_SEARCHES_BY_CATEGORY
    from job_assistant.search_builder import build_searches_from_catalog

    categories = config.catalog_categories
    if not categories:
        categories = list(MAIN_ROLE_SEARCHES_BY_CATEGORY.keys())

    entries = build_searches_from_catalog(
        categories,
        config.catalog_countries,
        max_titles_per_category=config.max_titles_per_category,
        indeed_categories=set(),
        max_post_age_days=config.max_post_age_days,
    )
    return [dict_to_search_config(entry) for entry in entries]
