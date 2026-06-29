from __future__ import annotations

import json
import urllib.parse
from typing import Any

from job_assistant.config import SourceConfig
from job_assistant.role_searches import category_short_name

LOCATIONS: dict[str, dict[str, Any]] = {
    "Canada": {
        "location": "Canada",
        "country_domain": "ca",
        "geo_id": "101174742",
        "country_code": "ca",
        "hiring_cafe_location": {
            "formatted_address": "Canada",
            "types": ["country"],
            "geometry": {"location": {"lat": 56.1304, "lon": -106.3468}},
            "id": "user_country",
            "address_components": [
                {
                    "long_name": "Canada",
                    "short_name": "CA",
                    "types": ["country"],
                }
            ],
            "options": {"flexible_regions": []},
        },
    },
    "USA": {
        "location": "United States",
        "country_domain": "us",
        "geo_id": "103644278",
        "country_code": "us",
        "hiring_cafe_location": {
            "formatted_address": "United States",
            "types": ["country"],
            "geometry": {"location": {"lat": 39.8283, "lon": -98.5795}},
            "id": "user_country",
            "address_components": [
                {
                    "long_name": "United States",
                    "short_name": "US",
                    "types": ["country"],
                }
            ],
            "options": {"flexible_regions": []},
        },
    },
}


def hiring_cafe_url(query: str, country: str, *, max_post_age_days: int = 7) -> str:
    loc = LOCATIONS[country]["hiring_cafe_location"]
    days = max(1, max_post_age_days)
    state = {
        "searchQuery": query,
        "dateFetchedPastNDays": days,
        "sortBy": "experience_asc",
        "locations": [loc],
    }
    encoded = urllib.parse.quote(json.dumps(state, separators=(",", ":")))
    return f"https://hiring.cafe/?searchState={encoded}"


def build_search_dict(
    category: str,
    title: str,
    country: str,
    *,
    include_indeed: bool = False,
    max_post_age_days: int = 7,
) -> dict[str, Any]:
    loc = LOCATIONS[country]
    short_role = category_short_name(category)
    name = f"{title} · {country}"
    sources: list[dict[str, Any]] = [
        {
            "type": "hiring_cafe",
            "name": f"HiringCafe {short_role}",
            "url": hiring_cafe_url(title, country, max_post_age_days=max_post_age_days),
        },
        {
            "type": "arbeitnow",
            "name": f"Arbeitnow {short_role}",
            "query": title,
            "location": loc["location"],
            "country_domain": loc["country_domain"],
        },
        {
            "type": "linkedin",
            "name": f"LinkedIn {short_role}",
            "query": title,
            "location": loc["location"],
            "geo_id": loc["geo_id"],
            "country_code": loc["country_code"],
        },
    ]
    if include_indeed:
        sources.append(
            {
                "type": "indeed",
                "name": f"Indeed {short_role}",
                "query": title,
                "location": loc["location"],
                "country_code": loc["country_code"],
            }
        )
    return {
        "name": name,
        "country": country,
        "role": short_role,
        "category": category,
        "sources": sources,
    }


def build_searches_from_catalog(
    categories: list[str],
    countries: list[str],
    *,
    max_titles_per_category: int = 2,
    indeed_categories: set[str] | None = None,
    max_post_age_days: int = 7,
) -> list[dict[str, Any]]:
    from job_assistant.role_searches import titles_for_categories

    indeed_categories = indeed_categories or set()
    searches: list[dict[str, Any]] = []
    for category, title in titles_for_categories(categories, max_titles_per_category):
        for country in countries:
            searches.append(
                build_search_dict(
                    category,
                    title,
                    country,
                    include_indeed=category in indeed_categories and country == "Canada",
                    max_post_age_days=max_post_age_days,
                )
            )
    return searches
