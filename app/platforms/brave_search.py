import asyncio
from urllib.parse import urlparse

import httpx

from app.config import Settings

SEARCH_URL = "https://api.search.brave.com/res/v1/web/search"
PLATFORM_QUERIES: dict[str, str] = {
    "Google": "",
    "LinkedIn": "site:linkedin.com/in",
    "X": "site:x.com OR site:twitter.com",
    "YouTube": "site:youtube.com",
    "Instagram": "site:instagram.com",
    "WhatsApp": "site:wa.me OR site:api.whatsapp.com",
    "Facebook": "site:facebook.com",
    "Email": 'email OR contact "@"',
    "Threads": "site:threads.net",
}
PLATFORM_DOMAINS: dict[str, tuple[str, ...]] = {
    "LinkedIn": ("linkedin.com",),
    "X": ("x.com", "twitter.com"),
    "YouTube": ("youtube.com", "youtu.be"),
    "Instagram": ("instagram.com",),
    "WhatsApp": ("wa.me", "api.whatsapp.com", "whatsapp.com"),
    "Facebook": ("facebook.com",),
    "Threads": ("threads.net",),
}


async def search_platform(platform: str, query: str, settings: Settings) -> list[dict]:
    platform_query = PLATFORM_QUERIES[platform]
    full_query = " ".join(part for part in (platform_query, query) if part).strip()
    async with httpx.AsyncClient(timeout=settings.search_timeout_seconds, trust_env=False) as client:
        for attempt in range(2):
            response = await client.get(
                SEARCH_URL,
                params={"q": full_query, "count": settings.max_results_per_platform},
                headers={"X-Subscription-Token": settings.brave_api_key, "Accept": "application/json"},
            )
            if response.status_code == 429 and attempt == 0:
                try:
                    delay = min(2.0, max(0.1, float(response.headers.get("retry-after", "0.5"))))
                except ValueError:
                    delay = 0.5
                await asyncio.sleep(delay)
                continue
            response.raise_for_status()
            payload = response.json()
            break
    out = []
    for item in payload.get("web", {}).get("results", []):
        url, title = str(item.get("url", "")), str(item.get("title", ""))
        if not url or not title:
            continue
        host = (urlparse(url).hostname or "").lower().removeprefix("www.")
        allowed = PLATFORM_DOMAINS.get(platform)
        if allowed and not any(host == domain or host.endswith("." + domain) for domain in allowed):
            continue
        # Email searches discover pages with contact details; the page itself is a web result.
        profile_platform = "Google" if platform == "Email" else platform
        out.append({"platform": profile_platform, "title": title[:300], "url": url, "snippet": str(item.get("description", ""))[:1200]})
    return out
