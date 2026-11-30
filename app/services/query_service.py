import json

import httpx
from pydantic import ValidationError

from app.config import Settings
from app.schemas import QueryIntent


async def understand_query(query: str, settings: Settings) -> tuple[QueryIntent, str | None]:
    fallback = QueryIntent(interest=query, audience=query, search_terms=[query])
    if not settings.openai_api_key:
        return fallback, "LLM is not configured; query understanding used a simple fallback."
    prompt = (
        "Parse this prospect search request into JSON with keys interest, audience, location "
        "(city, state, country; use null if absent), target_type (individual, business, either), "
        "and search_terms (up to 6 concise phrases). Do not add missing facts.\nRequest: " + query
    )
    try:
        async with httpx.AsyncClient(timeout=settings.llm_timeout_seconds, trust_env=False) as client:
            response = await client.post(
                settings.openai_base_url.rstrip("/") + "/chat/completions",
                headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                json={"model": settings.openai_model, "temperature": 0,
                      "response_format": {"type": "json_object"},
                      "messages": [{"role": "system", "content": "Extract intent only. Return JSON and do not invent missing details."},
                                   {"role": "user", "content": prompt}]},
            )
            response.raise_for_status()
            payload = json.loads(response.json()["choices"][0]["message"]["content"])
        return QueryIntent.model_validate(payload), None
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, ValidationError):
        return fallback, "LLM query understanding failed; a simple fallback was used."
