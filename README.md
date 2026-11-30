# AI Website Link Analysis API

A FastAPI service that fetches a public website, extracts readable page content, and asks an LLM for structured brand, competitor, search query, SEO, service, and audience analysis.

## Features

- `POST /link-analysis` takes a website URL and returns typed JSON for all five assignment sections.
- Uses the actual page title, meta description, headings, and text as evidence.
- Rejects localhost/private/reserved destinations, credentials in URLs, nonstandard ports, and unsafe redirect targets (each redirect is checked again).
- Limits page size, extracted text, request time, and redirect count.
- Uses an OpenAI-compatible Chat Completions endpoint and validates every LLM field with Pydantic before returning it.
- Competitors are explicitly labeled as AI suggestions unless supported by the submitted page. The API does not invent search volume or ranking data.
- Short in-memory cache reduces repeated LLM calls. It is per process and expires; it is not a persistent data store.
- `/docs` provides interactive OpenAPI documentation and `/health` is a deployment health check.

## Run locally

Requires Python 3.11 or newer.

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and set a valid `OPENAI_API_KEY`. Then run:

```powershell
uvicorn app.main:app --host 0.0.0.0 --port 4000 --reload
```

Open `http://localhost:4000/docs`.

## Request

```http
POST /link-analysis
Content-Type: application/json
```

```json
{
  "url": "https://example.com"
}
```

Example with curl:

```bash
curl -X POST http://localhost:4000/link-analysis \
  -H 'Content-Type: application/json' \
  -d '{"url":"https://example.com"}'
```

## Response shape

The live output is validated against the Pydantic schemas in `app/schemas.py`. A shortened example follows; lists may contain more entries.

```json
{
  "success": true,
  "website": "https://example.com/",
  "brand": {
    "name": "Example Company",
    "category": "Business category found on the page",
    "summary": "Summary grounded in the submitted website content.",
    "products_and_services": ["A service described on the site"]
  },
  "analysis": {
    "competitor_analysis": {
      "brand_overview": "Overview based on extracted page content.",
      "competitors": [
        {
          "name": "Suggested competitor",
          "website": "https://competitor.example",
          "overview": "Potential competitor in a related category; verify independently.",
          "strengths": ["Potentially broader offering"],
          "weaknesses_or_gaps": ["Needs independent research"],
          "evidence_type": "ai_suggestion"
        }
      ],
      "brand_strengths": ["A differentiator stated on the submitted site"],
      "competitive_advantages": ["A potential positioning advantage"],
      "opportunities": ["A specific improvement suggestion"],
      "note": "Competitor names and facts are suggestions, not independently researched findings."
    },
    "target_search_queries": [
      {
        "query": "example service for small business",
        "platforms": ["Google", "LinkedIn"],
        "intent": "Commercial research",
        "business_relevance": "Matches a service described on the page.",
        "target_audience": "Small business decision makers"
      }
    ],
    "seo_improvements": {
      "primary_keyword": "example service",
      "secondary_keywords": ["related service"],
      "long_tail_keywords": ["example service for small businesses"],
      "relevant_business_keywords": ["business solution"],
      "recommended_title": "Example Service for Small Businesses | Example Company",
      "title_rationale": "Leads with the service and names the audience.",
      "meta_description": "A concise description based on the actual page offering.",
      "supporting_content": ["Create a detailed service landing page."]
    },
    "top_services": [
      {
        "name": "A service found on the site",
        "description": "Short explanation grounded in the page.",
        "target_industry": "Industry identified or marked as uncertain",
        "target_customer": "Likely customer based on the offering",
        "main_benefit": "Benefit described or reasonably inferred",
        "evidence_type": "website_evidence"
      }
    ],
    "target_audience": {
      "primary_audience": ["Audience supported by website evidence"],
      "secondary_audience": [],
      "industries": [],
      "business_types": [],
      "customer_profiles": [],
      "geography": [],
      "customer_needs": [],
      "interests": [],
      "recommended_marketing_segments": []
    }
  },
  "content_sources": ["https://example.com/"],
  "warnings": [
    "Competitor suggestions are AI-generated unless explicitly marked as website evidence; verify them independently.",
    "Search queries are suggestions. No search volume or ranking data was retrieved."
  ]
}
```

## Configuration

| Variable | Default | Description |
|---|---|---|
| `OPENAI_API_KEY` | unset | Provider API key (required for analysis) |
| `OPENAI_MODEL` | `gpt-6-luna` | Model ID sent to the configured endpoint |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | OpenAI-compatible API base URL |
| `REQUEST_TIMEOUT_SECONDS` | `20` | Website fetch timeout |
| `LLM_TIMEOUT_SECONDS` | `60` | LLM timeout |
| `MAX_PAGE_BYTES` | `1500000` | Maximum downloaded HTML size |
| `MAX_CONTENT_CHARS` | `16000` | Maximum extracted text sent to the LLM |
| `CACHE_TTL_SECONDS` | `900` | Per-process cache lifetime; set `0` to disable |
| `CACHE_MAX_ENTRIES` | `128` | Maximum cached responses per process |

Although the setting is named `OPENAI_*`, any provider implementing the OpenAI Chat Completions request/response format can be configured using its base URL and model identifier. Provider-specific format differences may require adapting `app/services/llm_service.py`.

## Model and cost comparison

Pricing below is USD per million text tokens on the providers' published standard API rates, checked **November 30, 2026**. Rates and model availability change; recheck the linked provider pages before deployment. The assignment app sends a single request with an estimated **6,000 input tokens** (prompt plus capped page content) and **1,500 output tokens**. These are planning estimates, not measured token counts or latency. Estimated costs use `input_tokens × input_rate + output_tokens × output_rate`.

| Provider / model | Input / output | Context | JSON support | Estimated call cost | Notes |
|---|---:|---:|---|---:|---|
| OpenAI `gpt-6-luna` | $0.05 / $0.25 | 1.05M tokens | Structured outputs supported | $0.000675 | Selected default: low published token price and native structured output support. |
| Google Gemini 2.5 Flash | $0.30 / $2.50 | 1M tokens | JSON response mode supported | $0.00555 | Strong context capacity; more expensive for this estimated request at published standard rates. |
| Anthropic Claude Haiku 5.5 | $0.10 / $0.50 (up to 100K input) | 200K tokens | Structured outputs available | $0.00135 | Low cost and latency-oriented; check whether provider interface integration is needed. |

The cost comparison is arithmetic on the stated token assumption, not a benchmark. No accuracy evaluation or provider latency measurement was run for this take-home. The model choice is a practical initial default, not a claim of highest accuracy. Validate quality using a small set of representative sites before production use. Provider API prices can differ by tier, processing mode, caching, region, and billing rules; only standard text token rates are compared here.

### Cost and quality controls

- Remove scripts, navigation, styles, repeated text, and irrelevant markup before prompting.
- Cap page bytes and prompt text; the application currently caps them at 1.5 MB and 16,000 characters.
- Cache successful URL analyses for 15 minutes in-process; use shared storage plus content-aware cache keys for a multi-instance deployment.
- Keep the response schema concise and request one analysis call per cache miss.
- Measure token usage, latency, and factual grounding over a fixed evaluation set before changing models or claiming benchmark results.
- For reliable competitor research, add a licensed search/market-data source and cite those records in output. Without it, this API labels competitor names as AI suggestions.

## Error behavior and security

- Invalid URL, private/local IP, or unsupported port: `400`.
- Website too large: `413`; insufficient page text: `422`.
- Website/LLM timeout: `504`; upstream/LLM failures: `502`.
- Missing API key: `503`.
- Outbound requests do not use environment proxy settings. Redirect destinations are revalidated and limited.
- Do not commit `.env`; `.gitignore` excludes it. Rotate any key accidentally exposed in source control.

## Deploy with Render

1. Push this project to a GitHub repository without `.env`.
2. In Render, choose **New + → Blueprint** and select the repository. `render.yaml` creates a Docker web service.
3. Set the secret `OPENAI_API_KEY` in the service environment. Keep it secret; do not put it in the repository.
4. Deploy and check `https://<your-service>.onrender.com/health`.
5. Use `https://<your-service>.onrender.com/docs` for interactive API docs and `POST https://<your-service>.onrender.com/link-analysis` for requests.

This repository does not contain a live demo URL; deployment requires your hosting account and provider API key.

## Submission checklist

- Publish the repository and make it public if required by the recruiter.
- Add a screenshot or log from your own successful run and update the README with the actual demo URL.
- Include the public repository, live demo, and `/docs` links in your submission.
- Only share personal details or follow external social accounts if you have verified the opportunity and are comfortable doing so.

## References

- Assignment: [Chivox AI Python Practical Test](https://github.com/chivoxai/practical-test/blob/main/link-analysis.md)
- OpenAI model and pricing: [GPT-6 Luna model page](https://developers.openai.com/api/docs/models) and [API pricing](https://developers.openai.com/api/docs/pricing)
- Gemini model pricing: [Gemini Developer API pricing](https://ai.google.dev/gemini-api/docs/pricing)
- Anthropic Haiku pricing: [Claude Haiku](https://www.anthropic.com/claude/haiku)
