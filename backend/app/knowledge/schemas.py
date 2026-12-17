"""Validated schemas for catalog entries and knowledge documents."""

from datetime import datetime
from typing import Literal

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field


class CatalogCategory(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    title: str = Field(min_length=2, max_length=100)
    description: str = Field(min_length=5, max_length=500)
    priority: int = Field(ge=1, le=5)
    status: Literal["planned", "collecting", "available"] = "planned"


class KnowledgeSource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z][a-z0-9-]*$")
    title: str = Field(min_length=2, max_length=160)
    url: AnyHttpUrl
    source_type: Literal["official_docs", "standard", "repository", "reference"]
    categories: list[str] = Field(min_length=1)
    technologies: list[str] = Field(default_factory=list)
    trust_level: Literal["primary", "secondary"] = "primary"
    license: str = Field(default="review_required", min_length=2, max_length=100)
    language: str = "en"
    version: str | None = Field(default=None, max_length=80)
    enabled: bool = True
    notes: str | None = Field(default=None, max_length=500)


class KnowledgeDocument(BaseModel):
    """Canonical metadata contract for a source document before chunking."""

    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(min_length=1, max_length=160)
    title: str = Field(min_length=1, max_length=500)
    canonical_url: AnyHttpUrl
    source_id: str
    source_domain: str
    source_type: Literal["official_docs", "standard", "repository", "reference"]
    category: str
    technology: str | None = None
    framework: str | None = None
    version: str | None = None
    language: str = "en"
    published_at: datetime | None = None
    retrieved_at: datetime
    updated_at: datetime | None = None
    license: str = "review_required"
    trust_level: Literal["primary", "secondary", "unverified"] = "unverified"
    verification_status: Literal["pending", "verified", "rejected"] = "pending"
    content_hash: str | None = Field(default=None, pattern=r"^[a-fA-F0-9]{32,128}$")
    parent_document_id: str | None = None


class KnowledgeCatalogResponse(BaseModel):
    categories: list[CatalogCategory]
    total: int


class KnowledgeSourcesResponse(BaseModel):
    sources: list[KnowledgeSource]
    total: int
