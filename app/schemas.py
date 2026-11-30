from typing import Literal

from pydantic import BaseModel, Field, field_validator

PlatformName = Literal["Google", "LinkedIn", "X", "YouTube", "Instagram", "WhatsApp", "Facebook", "Email", "Threads"]


class DiscoveryRequest(BaseModel):
    query: str = Field(min_length=5, max_length=500)

    @field_validator("query")
    @classmethod
    def strip_query(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 5:
            raise ValueError("query must contain at least 5 non-space characters")
        return value


class Location(BaseModel):
    city: str | None = None
    state: str | None = None
    country: str | None = None


class QueryIntent(BaseModel):
    interest: str
    audience: str
    location: Location = Field(default_factory=Location)
    target_type: Literal["individual", "business", "either"] = "either"
    search_terms: list[str] = Field(default_factory=list, max_length=8)


class SocialLink(BaseModel):
    platform: PlatformName
    link: str


class Prospect(BaseModel):
    name: str
    location: str | None = None
    social_link: list[SocialLink] = Field(default_factory=list)
    relevance: float = Field(ge=0, le=1)
    relevance_reason: str
    evidence: list[str] = Field(default_factory=list)


class PlatformStatus(BaseModel):
    platform: PlatformName
    status: Literal["ok", "no_results", "unavailable"]
    result_count: int = 0
    message: str | None = None


class DiscoveryResponse(BaseModel):
    success: bool
    query: str
    understood_query: QueryIntent
    total_prospects: int
    prospects: list[Prospect]
    platform_status: list[PlatformStatus]
    discovery_sources: list[str]
    warnings: list[str] = Field(default_factory=list)
