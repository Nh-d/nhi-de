from datetime import datetime

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    service: str
    nmf_global_ready: bool


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str = ""


class ProjectTopicOut(BaseModel):
    id: int
    topic_index: int
    top_keywords: list[str]
    weight_percentage: float
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


class ResourceOut(BaseModel):
    id: int
    project_id: int
    source_type: str
    title: str
    source_uri: str
    status: str
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


class ProjectOut(BaseModel):
    id: int
    name: str
    description: str
    created_at: datetime | None = None
    updated_at: datetime | None = None
    deleted_at: datetime | None = None
    topics: list[ProjectTopicOut] = []
    resources: list[ResourceOut] = []

    model_config = {"from_attributes": True}


class WebSearchIngestRequest(BaseModel):
    project_id: int
    query: str = Field(..., min_length=2, max_length=500)
    num_results: int = Field(default=20, ge=1, le=40)


class IngestTaskResponse(BaseModel):
    task_id: str
    project_id: int
    status: str
    message: str


class QueryRequest(BaseModel):
    project_id: int
    question: str = Field(..., min_length=2, max_length=2000)


class CitationChunk(BaseModel):
    citation_index: int
    chunk_id: int
    resource_id: int
    title: str
    source_uri: str
    page_number: int | None
    dominant_topic_id: int | None
    topic_keywords: list[str] = []
    similarity: float
    excerpt: str
