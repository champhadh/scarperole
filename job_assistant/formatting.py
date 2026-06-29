from __future__ import annotations

COUNTRY_STYLE: dict[str, dict[str, str]] = {
    "Canada": {
        "badge": "🟥",
        "flag": "🇨🇦",
        "label": "CANADA",
    },
    "USA": {
        "badge": "🟦",
        "flag": "🇺🇸",
        "label": "USA",
    },
}

ROLE_STYLE: dict[str, dict[str, str]] = {
    "Software Developer": {"badge": "💻", "label": "Software Developer"},
    "IT": {"badge": "🖥️", "label": "IT"},
    "CyberSecurity": {"badge": "🔒", "label": "CyberSecurity"},
    "DevOps Engineer": {"badge": "⚙️", "label": "DevOps Engineer"},
    "IT Support": {"badge": "🖥️", "label": "IT Support"},
    "App Support": {"badge": "🛠️", "label": "App Support"},
    "SOC / Security": {"badge": "🔒", "label": "SOC / Security"},
    "Security GRC": {"badge": "📋", "label": "Security GRC"},
    "QA / Testing": {"badge": "🧪", "label": "QA / Testing"},
    "Data / BI": {"badge": "📊", "label": "Data / BI"},
    "Data / AI / ML": {"badge": "🤖", "label": "Data / AI / ML"},
    "Software Dev": {"badge": "💻", "label": "Software Dev"},
    "Cybersecurity": {"badge": "🔒", "label": "Cybersecurity"},
    "Data / Analytics": {"badge": "📊", "label": "Data / Analytics"},
    "Cloud / Infra": {"badge": "☁️", "label": "Cloud / Infra"},
    "Implementation": {"badge": "💡", "label": "Implementation"},
    "Web / Full Stack": {"badge": "🌐", "label": "Web / Full Stack"},
    "Mobile Dev": {"badge": "📱", "label": "Mobile Dev"},
    "Lang Developer": {"badge": "⌨️", "label": "Lang Developer"},
    "Cloud / DevOps": {"badge": "☁️", "label": "Cloud / DevOps"},
    "Network / NOC": {"badge": "🔗", "label": "Network / NOC"},
    "Solutions": {"badge": "💡", "label": "Solutions"},
    "Business Analyst": {"badge": "📈", "label": "Business Analyst"},
    "Enterprise IT": {"badge": "🏢", "label": "Enterprise IT"},
    "GIS": {"badge": "🗺️", "label": "GIS"},
    "Tech Writing": {"badge": "✍️", "label": "Tech Writing"},
    "DevRel / Training": {"badge": "🎓", "label": "DevRel / Training"},
    "IT Coordinator": {"badge": "📁", "label": "IT Coordinator"},
    "Digital / Ecommerce": {"badge": "🛒", "label": "Digital / Ecommerce"},
    "Embedded": {"badge": "🔧", "label": "Embedded"},
    "Game / UI": {"badge": "🎮", "label": "Game / UI"},
}

RECENCY_STYLE: dict[str, dict[str, str]] = {
    "24h": {"badge": "🟢", "label": "NEW · 24h"},
    "week": {"badge": "🟡", "label": "THIS WEEK"},
}


def format_recency_badge(recency: str) -> str:
    info = RECENCY_STYLE.get(recency, {"badge": "⬜", "label": recency})
    return f"{info['badge']} {info['label']}"


def format_search_badge(country: str, role: str, recency: str = "") -> str:
    country_info = COUNTRY_STYLE.get(country, {"badge": "⬜", "flag": "", "label": country.upper()})
    role_info = ROLE_STYLE.get(role, {"badge": "📋", "label": role})
    flag = country_info["flag"]
    flag_part = f"{flag} " if flag else ""
    parts = [
        f"{country_info['badge']} {flag_part}{country_info['label']} · "
        f"{role_info['badge']} {role_info['label']}"
    ]
    if recency:
        parts.append(format_recency_badge(recency))
    return " · ".join(parts)
