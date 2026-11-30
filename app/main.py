from fastapi import FastAPI, Depends

from app.config import Settings, get_settings
from app.schemas import AnalysisRequest, AnalysisResponse
from app.services.analysis_service import analyze_url

app = FastAPI(
    title="AI Website Link Analysis API",
    description="Analyze website content for brand, competitor, search query, SEO, service, and audience insights.",
    version="1.0.0",
)


@app.get("/health", tags=["operations"])
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/link-analysis", response_model=AnalysisResponse, tags=["analysis"])
async def link_analysis(
    request: AnalysisRequest,
    settings: Settings = Depends(get_settings),
) -> AnalysisResponse:
    return await analyze_url(str(request.url), settings)
