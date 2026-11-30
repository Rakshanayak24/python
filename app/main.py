from fastapi import Depends, FastAPI, HTTPException

from app.config import Settings, get_settings
from app.schemas import DiscoveryRequest, DiscoveryResponse
from app.services.discovery_service import discover

app = FastAPI(
    title="AI Multi-Platform Prospect Discovery API",
    description="Discover public prospects from indexed search results and consolidate verified public profiles.",
    version="2.0.0",
)


@app.get("/health", tags=["operations"])
async def health(settings: Settings = Depends(get_settings)) -> dict[str, str | bool]:
    return {"status": "ok", "search_configured": bool(settings.brave_api_key), "llm_configured": bool(settings.openai_api_key)}


@app.post("/prospect-discovery", response_model=DiscoveryResponse, tags=["discovery"])
async def prospect_discovery(
    request: DiscoveryRequest,
    settings: Settings = Depends(get_settings),
) -> DiscoveryResponse:
    if not settings.brave_api_key:
        raise HTTPException(status_code=503, detail="Search is not configured. Set BRAVE_API_KEY.")
    return await discover(request.query.strip(), settings)
