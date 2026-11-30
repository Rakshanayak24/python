# AI Multi-Platform Prospect Discovery API

FastAPI prototype that parses a natural-language prospect query, searches public indexed pages, filters matching results, extracts contact strings visible in search snippets, and returns structured JSON.

## Important scope and source limits

The assessment asks for discovery across Google, LinkedIn, X, YouTube, Instagram, WhatsApp, Facebook, Email, and Threads. This prototype uses the **Brave Search API** as one authorized public web index and issues domain-scoped queries for each social platform. Google Custom Search JSON API is not available to new customers, so the `Google` slot represents broad public web discovery through Brave, not results retrieved from Google's index. This limitation is returned in warnings. The prototype does not call or scrape the social platforms directly, access private profiles, or bypass authentication. A returned URL is a search result and should be checked before treating it as a verified person/profile. The application reports per-platform failures and includes source URLs and snippets as evidence.

The current implementation does not use a separate official API for each social network. Search coverage depends on what the public search index has indexed and on the Brave API key/account. Contact extraction is limited to email/phone strings present in the returned result title/snippet; it does not guess addresses or visit private content. Phone values are represented as `tel:` links under the required `social_link` array. Name-only matches are not merged; duplicate records merge only on an exact extracted public email or phone match.

## API

`POST /prospect-discovery` on port 4000.

```json
{"query":"Football lovers in Washington DC in USA"}
```

Example curl:

```bash
curl -X POST http://localhost:4000/prospect-discovery \
  -H 'Content-Type: application/json' \
  -d '{"query":"Startup founders in London UK"}'
```

The response includes `understood_query`, `total_prospects`, a `prospects` array with name/location/social links/relevance/evidence, and `platform_status` for all nine requested discovery surfaces. With unavailable credentials or provider failures, the API returns a clear error or per-platform unavailable status; it never invents prospects to fill the response.

The assignment's five sample requests can be tried one at a time in `/docs`:

```text
Football lovers in Washington DC in USA
Digital marketing agency owners in New York USA
Startup founders in London UK
Cricket lovers in Ahmedabad India
Restaurant owners in Dubai UAE
```

No live sample results are included in this repository because they require a configured search API key; example names or contacts must not be fabricated.

`examples/requests.http` contains runnable requests for the five prompts. `examples/response-shape.json` is a schema illustration only, not captured live output.

Other routes: `GET /health` shows whether API credentials are configured; `GET /docs` is the interactive OpenAPI UI.

## Run locally (PowerShell)

Requires Python 3.11+.

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Put your provider keys in `.env`, then run:

```powershell
uvicorn app.main:app --host 0.0.0.0 --port 4000 --reload
```

Open `http://localhost:4000/docs` and send a request. Never commit `.env` or publish provider keys.

## Configuration

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `BRAVE_API_KEY` | Yes | — | Public web search API key |
| `OPENAI_API_KEY` | No | — | Enables LLM query understanding and evidence-based relevance classification |
| `OPENAI_MODEL` | No | `gpt-6-luna` | OpenAI-compatible model ID |
| `OPENAI_BASE_URL` | No | `https://api.openai.com/v1` | OpenAI-compatible API base URL |
| `SEARCH_TIMEOUT_SECONDS` | No | `15` | Per-search timeout |
| `LLM_TIMEOUT_SECONDS` | No | `30` | LLM timeout |
| `MAX_RESULTS_PER_PLATFORM` | No | `5` | Results requested for each platform query |
| `CACHE_TTL_SECONDS` | No | `300` | In-memory result cache lifetime; set `0` to disable |

Without `OPENAI_API_KEY`, a deterministic query fallback and keyword relevance filter run, and the response tells you that the LLM step was unavailable. Without `BRAVE_API_KEY`, the endpoint returns `503` because actual prospect discovery cannot happen.

## Discovery and deduplication flow

1. Validate query length with Pydantic.
2. Parse audience, interest, target type, and location with the LLM when configured.
3. Generate searches against a general web index and platform-specific public domains.
4. Keep only records selected by evidence-based LLM classification (or the transparent keyword fallback).
5. Build profile links from search result URLs only; collect public contacts only from result text.
6. Merge records only when an exact public email or phone appears across records.
7. Validate the response model and include evidence and platform status.

Search result titles/snippets can be incomplete or stale. The API's relevance score is a screening estimate, not identity verification. Review evidence and open the source before outreach.

## LLM comparison and recommendation

Provider-published standard text prices checked **November 30, 2026**. For an estimated 2,500 input tokens and 500 output tokens per request, the token-only cost is calculated as `input × rate + output × rate`. These token counts, response times, and accuracy are estimates; this repository has no measured latency or accuracy benchmark. Search API charges are separate. Prices, model availability, and model IDs can change; recheck provider docs before use.

| Provider/model | Input / output per 1M tokens | Context | Structured JSON | Estimated LLM cost/request |
|---|---:|---:|---|---:|
| OpenAI `gpt-6-luna` | $0.10 / $0.50 | 1.05M | Supported | $0.00050 |
| Google Gemini 2.5 Flash | $0.30 / $2.50 | 1M | JSON response mode | $0.00200 |
| Anthropic Claude Haiku 5.5 | $0.10 / $0.50 up to 100K input | 1M | Structured output/API JSON mode; verify endpoint | $0.00050 |

**Initial recommendation: GPT-6 Luna.** It is a low-cost model with structured output support and a context window much larger than this prototype's prompt. Use it for intent parsing and batch relevance classification. Haiku 5.5 is a cost/latency-oriented alternative; Gemini 2.5 Flash is an alternative with large context. There is no evidence here that one model is more accurate than another for prospect matching; compare against a labeled query set before making an accuracy claim.

Cost controls: cache repeated queries briefly, use one LLM classification request for a compact batch of search results, keep only snippets and needed fields, apply deterministic validation and deduplication in Python, and set per-platform result limits. One request may make nine search API calls; at Brave's published $5/1,000 request rate, nine searches are approximately $0.045 per API request, before any applicable credits/taxes. Reduce platform queries or results when budget matters.

## Deployment

The included `Dockerfile` and `render.yaml` can be used as a Render blueprint:

1. Push this public repository to GitHub.
2. In Render, create a Blueprint from the repository.
3. Set `BRAVE_API_KEY` (and optionally `OPENAI_API_KEY`) as secret environment values.
4. Deploy, then verify `/health`, `/docs`, and `POST /prospect-discovery` on the live host.

No live demo is currently deployed. Do not claim a demo URL until you deploy and check it.

## LLM and search references

- Assignment: [AI-Powered Multi-Platform Prospect Discovery API](https://github.com/chivoxai/practical-test/blob/main/ai-prospect-discovery.md)
- Brave Search API [web search docs](https://api-dashboard.search.brave.com/app/documentation/web-search) and [pricing](https://brave.com/search/api/)
- OpenAI [GPT-6 Luna model](https://developers.openai.com/api/docs/models/gpt-6-luna)
- Google [Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing)
- Anthropic [Claude Haiku pricing and model notes](https://www.anthropic.com/claude/haiku)
- Google [Custom Search JSON API availability and pricing](https://developers.google.com/custom-search/v1/overview)
