import hashlib
import time
from collections import OrderedDict

from app.config import Settings
from app.schemas import AnalysisResponse
from app.services.llm_service import analyze
from app.services.website_extractor import extract_website


class AnalysisCache:
    def __init__(self) -> None:
        self.entries: OrderedDict[str, tuple[float, dict]] = OrderedDict()

    def get(self, key: str, settings: Settings) -> dict | None:
        entry = self.entries.get(key)
        if not entry:
            return None
        expires, value = entry
        if expires <= time.monotonic():
            self.entries.pop(key, None)
            return None
        self.entries.move_to_end(key)
        return value

    def put(self, key: str, value: dict, settings: Settings) -> None:
        if settings.cache_ttl_seconds <= 0:
            return
        self.entries[key] = (time.monotonic() + settings.cache_ttl_seconds, value)
        self.entries.move_to_end(key)
        while len(self.entries) > settings.cache_max_entries:
            self.entries.popitem(last=False)


cache = AnalysisCache()


async def analyze_url(url: str, settings: Settings) -> AnalysisResponse:
    normalized = url.rstrip("/")
    key = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    cached = cache.get(key, settings)
    if cached:
        return AnalysisResponse.model_validate(cached)
    content = await extract_website(url, settings)
    brand, analysis = await analyze(content, settings)
    warnings = [
        "Competitor suggestions are AI-generated unless explicitly marked as website evidence; verify them independently.",
        "Search queries are suggestions. No search volume or ranking data was retrieved.",
    ]
    result = AnalysisResponse(
        website=content.url,
        brand=brand,
        analysis=analysis,
        content_sources=content.source_urls,
        warnings=warnings,
    )
    cache.put(key, result.model_dump(mode="json"), settings)
    return result
