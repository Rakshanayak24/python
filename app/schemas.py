from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class AnalysisRequest(BaseModel):
    url: HttpUrl


class Brand(BaseModel):
    name: str
    category: str
    summary: str
    products_and_services: list[str] = Field(default_factory=list)


class Competitor(BaseModel):
    name: str
    website: str | None = None
    overview: str
    strengths: list[str] = Field(default_factory=list)
    weaknesses_or_gaps: list[str] = Field(default_factory=list)
    evidence_type: Literal["website_evidence", "ai_suggestion"]


class CompetitorAnalysis(BaseModel):
    brand_overview: str
    competitors: list[Competitor] = Field(default_factory=list)
    brand_strengths: list[str] = Field(default_factory=list)
    competitive_advantages: list[str] = Field(default_factory=list)
    opportunities: list[str] = Field(default_factory=list)
    note: str


class SearchQuery(BaseModel):
    query: str
    platforms: list[Literal["Google", "Facebook", "Instagram", "LinkedIn", "X"]]
    intent: str
    business_relevance: str
    target_audience: str


class SEOImprovements(BaseModel):
    primary_keyword: str
    secondary_keywords: list[str] = Field(default_factory=list)
    long_tail_keywords: list[str] = Field(default_factory=list)
    relevant_business_keywords: list[str] = Field(default_factory=list)
    recommended_title: str
    title_rationale: str
    meta_description: str
    supporting_content: list[str] = Field(default_factory=list)


class Service(BaseModel):
    name: str
    description: str
    target_industry: str
    target_customer: str
    main_benefit: str
    evidence_type: Literal["website_evidence", "inferred_recommendation"]


class TargetAudience(BaseModel):
    primary_audience: list[str] = Field(default_factory=list)
    secondary_audience: list[str] = Field(default_factory=list)
    industries: list[str] = Field(default_factory=list)
    business_types: list[str] = Field(default_factory=list)
    customer_profiles: list[str] = Field(default_factory=list)
    geography: list[str] = Field(default_factory=list)
    customer_needs: list[str] = Field(default_factory=list)
    interests: list[str] = Field(default_factory=list)
    recommended_marketing_segments: list[str] = Field(default_factory=list)


class Analysis(BaseModel):
    competitor_analysis: CompetitorAnalysis
    target_search_queries: list[SearchQuery] = Field(min_length=5, max_length=5)
    seo_improvements: SEOImprovements
    top_services: list[Service] = Field(min_length=1, max_length=5)
    target_audience: TargetAudience


class AnalysisResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    success: Literal[True] = True
    website: str
    brand: Brand
    analysis: Analysis
    content_sources: list[str]
    warnings: list[str] = Field(default_factory=list)
