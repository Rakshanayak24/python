import json

import httpx
from fastapi import HTTPException
from pydantic import ValidationError

from app.config import Settings
from app.schemas import Analysis, Brand
from app.services.website_extractor import WebsiteContent


SYSTEM_PROMPT = """You are a careful website and SEO analyst. Use only the supplied page title, description, URL and extracted page text as evidence for the brand and services. Do not claim competitor facts, rankings, search volumes, or geographic coverage without evidence. Competitors may be suggestions: label each competitor evidence_type='ai_suggestion' and clearly explain this in the note. For services use evidence_type='website_evidence' only when stated on page; otherwise use inferred_recommendation. Keep recommendations specific to this business. Return only JSON matching the requested schema. Produce exactly five search queries, each with relevant platforms, and 1-5 services. If information is unavailable, state that uncertainty instead of inventing facts."""


def _schema() -> dict:
    schema = Analysis.model_json_schema()
    schema["additionalProperties"] = False
    return schema


async def analyze(content: WebsiteContent, settings: Settings) -> tuple[Brand, Analysis]:
    if not settings.openai_api_key:
        raise HTTPException(status_code=503, detail="LLM is not configured. Set OPENAI_API_KEY in the environment.")
    evidence = {
        "url": content.url,
        "title": content.title,
        "meta_description": content.description,
        "page_text": content.text,
    }
    body = {
        "model": settings.openai_model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": "Analyze this website evidence. Return one JSON object with keys brand and analysis. The brand object has name, category, summary, products_and_services. The analysis object follows this JSON schema: " + json.dumps(_schema()) + "\n\nEvidence:\n" + json.dumps(evidence, ensure_ascii=False)},
        ],
        "response_format": {"type": "json_object"},
    }
    endpoint = settings.openai_base_url.rstrip("/") + "/chat/completions"
    try:
        async with httpx.AsyncClient(timeout=settings.llm_timeout_seconds, trust_env=False) as client:
            response = await client.post(endpoint, headers={"Authorization": f"Bearer {settings.openai_api_key}"}, json=body)
            response.raise_for_status()
            raw = response.json()["choices"][0]["message"]["content"]
            payload = json.loads(raw)
            brand = Brand.model_validate(payload["brand"])
            analysis = Analysis.model_validate(payload["analysis"])
            return brand, analysis
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="The LLM request timed out.")
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=502, detail=f"LLM provider returned HTTP {exc.response.status_code}.")
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, ValidationError):
        raise HTTPException(status_code=502, detail="The LLM provider returned an invalid or unusable response.")
