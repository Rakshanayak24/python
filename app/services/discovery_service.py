import asyncio
import hashlib
import time
from collections import OrderedDict

from fastapi import HTTPException
import httpx

from app.config import Settings
from app.platforms.brave_search import PLATFORM_QUERIES, search_platform
from app.schemas import DiscoveryResponse, PlatformStatus, Prospect
from app.services.prospect_service import consolidate, make_prospect
from app.services.query_service import understand_query
from app.services.relevance_service import classify

cache: OrderedDict[str, tuple[float, dict]] = OrderedDict()


async def discover(query: str, settings: Settings) -> DiscoveryResponse:
    key = hashlib.sha256(query.casefold().encode()).hexdigest()
    cached = cache.get(key)
    if cached and cached[0] > time.monotonic():
        cache.move_to_end(key)
        return DiscoveryResponse.model_validate(cached[1])

    intent, intent_warning = await understand_query(query, settings)
    location = ", ".join(part for part in (intent.location.city, intent.location.state, intent.location.country) if part)
    query_parts = [query, *intent.search_terms[:3]]
    if location and location.casefold() not in query.casefold():
        query_parts.append(location)
    search_query = " ".join(dict.fromkeys(query_parts))[:500]
    platforms = list(PLATFORM_QUERIES)
    responses = await asyncio.gather(*(search_platform(p, search_query, settings) for p in platforms), return_exceptions=True)
    statuses: list[PlatformStatus] = []
    candidates: list[dict] = []
    for platform, response in zip(platforms, responses):
        if isinstance(response, Exception):
            statuses.append(PlatformStatus(platform=platform, status="unavailable", message="Search provider request failed."))
        else:
            statuses.append(PlatformStatus(platform=platform, status="ok" if response else "no_results", result_count=len(response)))
            candidates.extend(response)
    if not candidates and all(status.status == "unavailable" for status in statuses):
        raise HTTPException(status_code=502, detail="All search provider requests failed.")

    judgements, relevance_warning = await classify(query, candidates, settings)
    terms = {word.casefold() for word in (intent.interest + " " + intent.audience).split() if len(word) > 3}
    prospects: list[Prospect] = []
    selected: list[tuple[dict, float, str]] = []
    if judgements is not None:
        for judgement in judgements:
            if judgement["relevant"]:
                selected.append((candidates[judgement["id"]], judgement["score"], judgement["reason"]))
    else:
        for candidate in candidates:
            text = f"{candidate['title']} {candidate['snippet']}".casefold()
            hits = sum(term in text for term in terms)
            if not terms or hits > 0:
                selected.append((candidate, min(0.95, 0.35 + 0.15 * hits), "Public search result matched query terms."))
    for candidate, score, reason in selected:
        text = f"{candidate['title']} {candidate['snippet']}".casefold()
        location_parts = [part for part in (intent.location.city, intent.location.state, intent.location.country) if part]
        supported_parts = [part for part in location_parts if part.casefold() in text]
        found_location = ", ".join(supported_parts) if supported_parts else None
        if found_location:
            reason += " The snippet also mentions the requested location."
        prospect = make_prospect(candidate, score, reason, found_location, intent.location.country)
        if prospect:
            prospects.append(prospect)
    prospects = consolidate(prospects)
    warnings = ["Discovery uses Brave Search public index results; it does not call platform APIs or access restricted profiles.",
                "Contact details are returned only when visible in the search result text; verify them independently.",
                "Profiles with the same name are not merged without an exact public contact match."]
    if intent_warning:
        warnings.append(intent_warning)
    if relevance_warning:
        warnings.append(relevance_warning)
    result = DiscoveryResponse(success=True, query=query, understood_query=intent, total_prospects=len(prospects),
                               prospects=prospects, platform_status=statuses,
                               discovery_sources=["Brave Search API public web index"], warnings=warnings)
    if settings.cache_ttl_seconds > 0:
        cache[key] = (time.monotonic() + settings.cache_ttl_seconds, result.model_dump(mode="json"))
        cache.move_to_end(key)
        while len(cache) > settings.cache_max_entries:
            cache.popitem(last=False)
    return result
