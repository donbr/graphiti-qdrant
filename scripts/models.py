"""
Pydantic v2 models for documentation refresh pipeline.

All data structures are type-safe and validated at runtime.
"""

from pydantic import BaseModel, Field, HttpUrl
from datetime import datetime
from enum import Enum
from typing import Optional


class EmbeddingModelType(str, Enum):
    """Supported embedding model types"""
    OPENAI = "openai"
    FASTEMBED = "fastembed"


class DocumentSource(BaseModel):
    """Configuration for a documentation source"""
    name: str
    llms_url: HttpUrl
    llms_full_url: HttpUrl
    pattern_type: str = "with_url"  # with_url, header_only, multi_level


class DownloadResult(BaseModel):
    """Result from downloading a single source"""
    source: str
    status: str  # success, failed
    size_bytes: int = 0
    error: Optional[str] = None
    duration_seconds: float


class DownloadManifest(BaseModel):
    """Complete download manifest"""
    timestamp: datetime = Field(default_factory=datetime.now)
    total_sources: int
    successful: int
    failed: int
    total_bytes: int
    total_duration_seconds: float
    sources: list[DownloadResult]


class DocumentPage(BaseModel):
    """Parsed documentation page"""
    doc_id: str
    title: str
    content: str
    source_name: str
    source_url: Optional[HttpUrl] = None
    content_length: int
    header_level: Optional[int] = None
    section_path: Optional[str] = None
    parent_title: Optional[str] = None
    parent_index: Optional[int] = None


class ProcessingResult(BaseModel):
    """Result from processing a single source"""
    source: str
    status: str
    pages_count: int = 0
    error: Optional[str] = None
    duration_seconds: float


class ProcessingManifest(BaseModel):
    """Complete processing manifest"""
    timestamp: datetime = Field(default_factory=datetime.now)
    total_sources: int
    total_pages: int
    total_duration_seconds: float
    sources: list[ProcessingResult]


class SyncStats(BaseModel):
    """Statistics from Qdrant sync"""
    pages_synced: int
    batches_processed: int
    duration_seconds: float
    snapshot_created: bool
    snapshot_name: Optional[str] = None


class SyncReport(BaseModel):
    """Complete sync report"""
    timestamp: datetime = Field(default_factory=datetime.now)
    collection_name: str
    embedding_model: EmbeddingModelType
    stats: SyncStats
    final_count: int
    cost_usd: float
    status: str


class PipelineReport(BaseModel):
    """End-to-end pipeline report"""
    timestamp: datetime = Field(default_factory=datetime.now)
    collection_name: str
    embedding_model: EmbeddingModelType
    download: DownloadManifest
    processing: ProcessingManifest
    sync: SyncReport
    total_duration_seconds: float
    total_cost_usd: float
