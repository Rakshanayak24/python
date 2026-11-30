import json

import httpx
from pydantic import BaseModel, Field, ValidationError

from app.config import Settings


class Judgement(BaseModel):
    id: int
    relevant: bool
    score: float = Field(ge=0, le=1)
    reason: str


class Judgements(BaseModel):
    matches: list[Judgement]


async def classify(query: str, candidates: list[dict], settings: Settings) -> tuple[list[dict] | None, str | None]:
    if not settings.openai_api_key:
        return None, "LLM relevance classification is not configured; deterministic keyword matching was used."
    compact = [{"id": index, "platform": item["platform"], "title": item["title"], "snippet": item["snippet"]}
               for index, item in enumerate(candidates)]
    prompt = (
        "For each candidate, decide whether its public title/snippet supports a match for the user's prospect query. "
        "Return JSON {matches:[{id,relevant,score,reason}]}. Use only the supplied integer ids; do not create names, "
        "locations, or facts. Mark irrelevant when evidence is weak. Score 0-1 based on explicit interest/audience/location evidence. "
        "Keep reason short and evidence-based.\nQUERY: " + query + "\nCANDIDATES: " + json.dumps(compact, ensure_ascii=False)
    )
    try:
        async with httpx.AsyncClient(timeout=settings.llm_timeout_seconds, trust_env=False) as client:
            response = await client.post(
                settings.openai_base_url.rstrip("/") + "/chat/completions",
                headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                json={"model": settings.openai_model, "temperature": 0, "response_format": {"type": "json_object"},
                      "messages": [{"role": "system", "content": "Classify only evidence supplied by the user. Return valid JSON."},
                                   {"role": "user", "content": prompt}]},
            )
            response.raise_for_status()
            payload = json.loads(response.json()["choices"][0]["message"]["content"])
            parsed = Judgements.model_validate(payload)
        return [item.model_dump() for item in parsed.matches if 0 <= item.id < len(candidates)], None
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, ValidationError):
        return None, "LLM relevance classification failed; deterministic keyword matching was used."
