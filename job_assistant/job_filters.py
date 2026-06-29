from __future__ import annotations

import re

from job_assistant.role_searches import (
    EXCLUDE_KEYWORDS,
    HARD_EXCLUDE_KEYWORDS,
    LEVEL_KEYWORDS,
)

TITLE_EXCLUDE_KEYWORDS = [
    "sr.",
    "sr ",
    "senior ",
    "staff ",
    "principal ",
    " lead ",
    "lead ",
    " manager",
    "manager ",
    "architect",
    "director",
    "head of",
    "vp ",
    "vice president",
    "chief ",
]

DESCRIPTION_EXCLUDE_KEYWORDS = [
    *EXCLUDE_KEYWORDS,
    *HARD_EXCLUDE_KEYWORDS,
]

FRENCH_REQUIREMENT_KEYWORDS = [
    "french required",
    "french language",
    "french fluency",
    "fluent in french",
    "fluency in french",
    "bilingual french",
    "bilingual (french",
    "bilingual english/french",
    "bilingual english and french",
    "english and french",
    "english/french",
    "français",
    "francais",
    "langue française",
    "langue francaise",
    "maitrise du français",
    "maîtrise du français",
    "maitrise du francais",
    "working language french",
    "french and english",
]

FRENCH_TITLE_KEYWORDS = [
    "développeur",
    "developpeur",
    "ingénieur",
    "ingenieur",
    "analyste",
    "technicien",
    "stagiaire",
    "spécialiste",
    "specialiste",
    "poste de",
    "emploi",
    "bilingue",
    "français",
    "francais",
    "chez ",
    " nous ",
    " vous ",
    "étudiant",
    "etudiant",
    "sécurité",
    "securite",
    "systèmes",
    "systemes",
    "réseau",
    "reseau",
    "administrateur",
]

FRENCH_STOPWORDS = [
    " le ",
    " la ",
    " les ",
    " des ",
    " une ",
    " pour ",
    " avec ",
    " dans ",
    " sur ",
    " est ",
    " sont ",
    " votre ",
    " notre ",
    " cette ",
    " ces ",
    " qui ",
    " que ",
]


def _has_french_characters(text: str) -> bool:
    return bool(re.search(r"[àâäéèêëïîôùûüçœæ]", text.lower()))


def _french_stopword_count(text: str) -> int:
    normalized = _normalize(text)
    return sum(1 for word in FRENCH_STOPWORDS if word in normalized)


def is_french_listing(title: str, description: str = "") -> tuple[bool, str]:
    """Detect French postings or roles requiring French."""
    title_text = title or ""
    full_text = f"{title_text} {description or ''}"

    hit = _find_keyword(full_text, FRENCH_REQUIREMENT_KEYWORDS)
    if hit:
        return True, f"french_required:{hit}"

    hit = _find_keyword(title_text, FRENCH_TITLE_KEYWORDS)
    if hit:
        return True, f"french_title:{hit}"

    if _has_french_characters(title_text):
        return True, "french_title:accented_characters"

    if _french_stopword_count(title_text) >= 2:
        return True, "french_title:language"

    if _has_french_characters(description) and _french_stopword_count(description) >= 3:
        return True, "french_description:language"

    return False, ""


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", f" {text.lower()} ")


def _find_keyword(text: str, keywords: list[str]) -> str | None:
    normalized = _normalize(text)
    for keyword in keywords:
        needle = f" {keyword.lower()} "
        if needle in normalized or keyword.lower() in normalized:
            return keyword
    return None


def _exceeds_experience_requirement(text: str) -> str | None:
    """Reject postings that require 3+ years (including ranges like 3-5 years)."""
    lower = text.lower()

    for match in re.finditer(r"\b(\d+)\s*-\s*(\d+)\+?\s*years?\b", lower):
        if int(match.group(1)) >= 3:
            return match.group(0)

    for match in re.finditer(r"\b(\d+)\+\s*years?\b", lower):
        if int(match.group(1)) >= 3:
            return match.group(0)

    for match in re.finditer(
        r"\b(?:minimum|min\.?|at\s+least|requires?|requiring|with)\s+(?:of\s+)?(\d+)\+?\s*years?\b",
        lower,
    ):
        if int(match.group(1)) >= 3:
            return match.group(0)

    for match in re.finditer(
        r"\b(\d+)\s+years?\s+(?:of\s+)?(?:relevant\s+|professional\s+)?experience\b",
        lower,
    ):
        years = int(match.group(1))
        if years < 3:
            continue
        before = lower[max(0, match.start() - 3) : match.start()]
        if re.search(r"\d-?$", before):
            continue
        return match.group(0)

    return None


def passes_job_filters(
    title: str,
    description: str = "",
    *,
    require_entry_level_signal: bool = False,
    exclude_french_jobs: bool = True,
) -> tuple[bool, str]:
    """Return (include, reason). reason is empty when include is True."""
    title_text = title or ""
    full_text = f"{title_text} {description or ''}"

    hit = _find_keyword(full_text, HARD_EXCLUDE_KEYWORDS)
    if hit:
        return False, f"hard_exclude:{hit}"

    if exclude_french_jobs:
        is_french, french_reason = is_french_listing(title_text, description)
        if is_french:
            return False, french_reason

    hit = _exceeds_experience_requirement(full_text)
    if hit:
        return False, f"experience_required:{hit}"

    hit = _find_keyword(title_text, TITLE_EXCLUDE_KEYWORDS)
    if hit:
        return False, f"title_exclude:{hit}"

    hit = _find_keyword(description, DESCRIPTION_EXCLUDE_KEYWORDS)
    if hit:
        return False, f"description_exclude:{hit}"

    if require_entry_level_signal:
        has_level_signal = _find_keyword(full_text, LEVEL_KEYWORDS) is not None
        if not has_level_signal:
            return False, "no_entry_level_signal"

    return True, ""
