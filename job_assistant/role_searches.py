from __future__ import annotations

# Primary entry-level title catalog — 9 lanes, interleaved when scanning (see titles_for_categories).

MAIN_ROLE_SEARCHES_BY_CATEGORY: dict[str, list[str]] = {
    "Software Development": [
        "Software Developer",
        "Software Engineer",
        "Web Developer",
        "Full Stack Developer",
        "Frontend Developer",
        "Backend Developer",
        "Application Developer",
        "Mobile Developer",
        "React Developer",
        "Python Developer",
        "Java Developer",
        "C# Developer",
        ".NET Developer",
    ],
    "IT Support": [
        "IT Support Analyst",
        "IT Support Specialist",
        "Technical Support Specialist",
        "Technical Support Analyst",
        "Service Desk Analyst",
        "Help Desk Analyst",
        "Desktop Support Technician",
        "User Support Technician",
        "Computer Support Technician",
    ],
    "Application / Software Support": [
        "Application Support Analyst",
        "Application Support Specialist",
        "Software Support Analyst",
        "Software Support Specialist",
        "Product Support Specialist",
        "Technical Support Engineer",
        "Support Engineer",
        "Production Support Analyst",
    ],
    "Cybersecurity": [
        "Cybersecurity Analyst",
        "Security Analyst",
        "Information Security Analyst",
        "IT Security Analyst",
        "SOC Analyst",
        "Security Operations Analyst",
        "Vulnerability Analyst",
        "GRC Analyst",
        "IT Risk Analyst",
    ],
    "QA / Testing": [
        "QA Analyst",
        "Software QA Analyst",
        "QA Tester",
        "Software Tester",
        "Test Analyst",
        "Automation Tester",
        "QA Automation Engineer",
        "Software Test Engineer",
    ],
    "Data / Analytics": [
        "Data Analyst",
        "Junior Data Analyst",
        "SQL Analyst",
        "Reporting Analyst",
        "Business Intelligence Analyst",
        "BI Analyst",
        "Database Analyst",
        "Data Quality Analyst",
        "ETL Developer",
    ],
    "Cloud / Infrastructure": [
        "Cloud Support Analyst",
        "Cloud Engineer",
        "Infrastructure Analyst",
        "Infrastructure Support Analyst",
        "Systems Administrator",
        "System Administrator",
        "Network Support Analyst",
        "Network Technician",
        "NOC Analyst",
        "DevOps Engineer",
    ],
    "Business / Systems Analyst": [
        "Business Analyst",
        "Business Systems Analyst",
        "Systems Analyst",
        "IT Business Analyst",
        "Technical Business Analyst",
        "Application Analyst",
        "Product Analyst",
        "IT Project Analyst",
    ],
    "Implementation / Consulting": [
        "Implementation Specialist",
        "Implementation Analyst",
        "Software Implementation Specialist",
        "Technical Implementation Specialist",
        "Solutions Analyst",
        "Technical Consultant",
        "Associate Technical Consultant",
        "Solutions Consultant",
    ],
}

ROLE_SEARCHES_BY_CATEGORY = MAIN_ROLE_SEARCHES_BY_CATEGORY

LEVEL_KEYWORDS = [
    "junior",
    "entry level",
    "new grad",
    "graduate",
    "recent graduate",
    "associate",
    "early career",
    "trainee",
    "level 1",
    "L1",
    "0-1 years",
    "0-2 years",
    "1-2 years",
    "intern",
    "co-op",
    "apprentice",
]

EXCLUDE_KEYWORDS = [
    "sr.",
    "staff",
    "principal",
    "lead",
    "manager",
    "architect",
    "director",
    "head of",
    "10+ years",
    "8+ years",
    "7+ years",
    "6+ years",
    "5+ years",
    "4+ years",
    "3+ years",
    "P.Eng",
    "clearance required",
    "must be bilingual french",
    "CPA required",
]

HARD_EXCLUDE_KEYWORDS = [
    "senior manager",
    "engineering manager",
    "director",
    "head of",
    "vp of",
    "chief technology officer",
    "cto",
    "principal engineer",
    "staff engineer",
    "solutions architect",
    "enterprise architect",
    "3+ years",
    "4+ years",
    "5+ years",
    "6+ years",
    "7+ years",
    "8+ years",
    "10+ years",
    "minimum 3 years",
    "minimum 4 years",
    "minimum 5 years",
    "at least 3 years",
    "at least 4 years",
    "at least 5 years",
    "5 years of experience",
    "7 years of experience",
    "10 years of experience",
    "us citizen required",
    "u.s. citizen required",
    "must be a us citizen",
    "must be a u.s. citizen",
    "top secret clearance",
    "ts/sci",
    "polygraph required",
    "p.eng required",
    "professional engineer required",
    "cpa required",
    "cfa required",
    "rn required",
    "nursing license required",
    "law degree required",
    "must be currently enrolled",
    "must return to school",
    "registered in a co-op program",
    "co-op student only",
    "unpaid internship",
    "commission only",
    "100% commission",
    "door to door",
]

RECOMMENDED_ACTIVE_CATEGORIES = list(MAIN_ROLE_SEARCHES_BY_CATEGORY.keys())

_CATEGORY_SHORT_NAMES = {
    "Software Development": "Software Dev",
    "IT Support": "IT Support",
    "Application / Software Support": "App Support",
    "Cybersecurity": "Cybersecurity",
    "QA / Testing": "QA / Testing",
    "Data / Analytics": "Data / Analytics",
    "Cloud / Infrastructure": "Cloud / Infra",
    "Business / Systems Analyst": "Business Analyst",
    "Implementation / Consulting": "Implementation",
}


def category_short_name(category: str) -> str:
    return _CATEGORY_SHORT_NAMES.get(category, category[:24])


def titles_for_categories(
    categories: list[str],
    max_per_category: int = 0,
) -> list[tuple[str, str]]:
    """Yield (category, title) pairs round-robin across categories (no single lane first)."""
    buckets: dict[str, list[str]] = {}
    for category in categories:
        titles = list(ROLE_SEARCHES_BY_CATEGORY.get(category, []))
        if max_per_category > 0:
            titles = titles[:max_per_category]
        if titles:
            buckets[category] = titles

    if not buckets:
        return []

    indices = {category: 0 for category in buckets}
    pairs: list[tuple[str, str]] = []
    while True:
        added = False
        for category in categories:
            titles = buckets.get(category)
            if not titles:
                continue
            idx = indices[category]
            if idx < len(titles):
                pairs.append((category, titles[idx]))
                indices[category] = idx + 1
                added = True
        if not added:
            break
    return pairs
