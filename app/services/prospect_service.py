import re
from urllib.parse import urlparse

import phonenumbers

from app.schemas import Prospect, SocialLink

EMAIL_RE = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+(?![\w.-])")
PHONE_RE = re.compile(r"(?<!\w)\+\d[\d ().-]{6,}\d(?!\w)")
REGION_CODES = {"usa": "US", "united states": "US", "uk": "GB", "united kingdom": "GB", "india": "IN", "uae": "AE", "united arab emirates": "AE"}


def clean_name(title: str) -> str:
    name = re.split(r"\s(?:\||–|—|•|-|:|·)\s", title, maxsplit=1)[0].strip()
    return re.sub(r"\s*\(@[^)]+\)\s*", " ", name).strip()[:120]


def make_prospect(result: dict, relevance: float, reason: str, location: str | None, country: str | None = None) -> Prospect | None:
    name, url, snippet = result.get("title", ""), result.get("url", ""), result.get("snippet", "")
    parsed = urlparse(url)
    if not name or len(name) < 2 or parsed.scheme != "https" or not parsed.netloc:
        return None
    if name.casefold() in {"google", "linkedin", "facebook", "instagram", "youtube", "x", "threads"}:
        return None
    links = [SocialLink(platform=result["platform"], link=url)]
    evidence_text = f"{result.get('title', '')} {snippet}"
    for email in set(EMAIL_RE.findall(evidence_text)):
        links.append(SocialLink(platform="Email", link=f"mailto:{email}"))
    for phone in set(PHONE_RE.findall(evidence_text)):
        region = REGION_CODES.get((country or "").casefold())
        try:
            parsed_phone = phonenumbers.parse(phone, region)
            if phonenumbers.is_valid_number(parsed_phone):
                links.append(SocialLink(platform="WhatsApp", link=f"tel:{phonenumbers.format_number(parsed_phone, phonenumbers.PhoneNumberFormat.E164)}"))
        except phonenumbers.NumberParseException:
            continue
    return Prospect(name=clean_name(name), location=location, social_link=links,
                    relevance=max(0, min(1, relevance)), relevance_reason=reason,
                    evidence=[url] + ([snippet] if snippet else []))


def consolidate(prospects: list[Prospect]) -> list[Prospect]:
    """Merge only on exact public contacts; do not merge people on name alone."""
    merged: list[Prospect] = []
    contact_owner: dict[str, list[tuple[str, int]]] = {}
    profile_owner: dict[str, int] = {}
    for person in prospects:
        contacts, profile_keys = set(), set()
        for link in person.social_link:
            if link.platform == "Email" or link.link.startswith("tel:"):
                contacts.add(link.link.casefold())
            elif link.platform not in {"Email", "WhatsApp"} or not link.link.startswith("tel:"):
                parsed = urlparse(link.link)
                profile_keys.add(f"{parsed.netloc}{parsed.path}".rstrip("/").casefold())
        normalized_name = re.sub(r"\W+", "", person.name.casefold())
        idx = next((profile_owner[key] for key in profile_keys if key in profile_owner), None)
        if idx is None:
            idx = next((owner for key in contacts for name, owner in contact_owner.get(key, []) if name == normalized_name), None)
        if idx is None:
            merged.append(person)
            idx = len(merged) - 1
        else:
            existing = merged[idx]
            known = {(item.platform, item.link) for item in existing.social_link}
            existing.social_link.extend(item for item in person.social_link if (item.platform, item.link) not in known)
            existing.evidence.extend(item for item in person.evidence if item not in existing.evidence)
            existing.relevance = max(existing.relevance, person.relevance)
            if not existing.location:
                existing.location = person.location
        for key in profile_keys:
            profile_owner[key] = idx
        for key in contacts:
            owners = contact_owner.setdefault(key, [])
            if not any(name == normalized_name for name, _ in owners):
                owners.append((normalized_name, idx))
    return merged
