from dataclasses import dataclass

import httpx
from bs4 import BeautifulSoup
from fastapi import HTTPException

from app.config import Settings
from app.utils.validators import redirect_target, validate_public_url


@dataclass
class WebsiteContent:
    url: str
    title: str
    description: str
    text: str
    source_urls: list[str]


async def extract_website(url: str, settings: Settings) -> WebsiteContent:
    current = url
    source_urls: list[str] = []
    timeout = httpx.Timeout(settings.request_timeout_seconds)
    async with httpx.AsyncClient(
        timeout=timeout,
        follow_redirects=False,
        trust_env=False,
        headers={"User-Agent": settings.user_agent, "Accept": "text/html,application/xhtml+xml"},
    ) as client:
        for _ in range(6):
            current = await validate_public_url(current)
            try:
                async with client.stream("GET", current) as response:
                    if response.status_code in {301, 302, 303, 307, 308}:
                        location = response.headers.get("location")
                        if not location:
                            raise HTTPException(status_code=502, detail="Website returned an invalid redirect.")
                        source_urls.append(str(response.url))
                        current = redirect_target(current, location)
                        continue
                    if response.status_code >= 400:
                        raise HTTPException(status_code=502, detail=f"Website returned HTTP {response.status_code}.")
                    content_type = response.headers.get("content-type", "").lower()
                    if "html" not in content_type and "xhtml" not in content_type:
                        raise HTTPException(status_code=422, detail="The URL did not return an HTML page.")
                    chunks = bytearray()
                    async for chunk in response.aiter_bytes():
                        chunks.extend(chunk)
                        if len(chunks) > settings.max_page_bytes:
                            raise HTTPException(status_code=413, detail="Website HTML exceeds the configured size limit.")
                    source_urls.append(str(response.url))
                    html = bytes(chunks)
                    break
            except httpx.TimeoutException:
                raise HTTPException(status_code=504, detail="Timed out while fetching the website.")
            except httpx.HTTPError:
                raise HTTPException(status_code=502, detail="Could not fetch the website.")
        else:
            raise HTTPException(status_code=502, detail="The website exceeded the redirect limit.")

    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    description_tag = soup.find("meta", attrs={"name": "description"})
    description = description_tag.get("content", "").strip() if description_tag else ""
    for node in soup(["script", "style", "noscript", "svg", "template", "nav", "footer"]):
        node.decompose()
    useful = []
    for node in soup.find_all(["h1", "h2", "h3", "p", "li", "main", "article"]):
        value = " ".join(node.get_text(" ", strip=True).split())
        if len(value) > 24 and value not in useful:
            useful.append(value)
    text = "\n".join(useful) or " ".join(soup.get_text(" ", strip=True).split())
    text = text[: settings.max_content_chars]
    if len(text) < 80:
        raise HTTPException(status_code=422, detail="Not enough readable page content was found to analyze.")
    return WebsiteContent(url=source_urls[-1], title=title[:300], description=description[:1000], text=text, source_urls=source_urls)
