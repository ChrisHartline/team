"""
Research Models - Kurt's Research Outputs

These models capture research findings, sources, and reports from Kurt.
Kurt researches technical approaches, best practices, and academic papers.
"""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field

from models.enums import ResearchSourceType


class ResearchSource(BaseModel):
    """A research source (paper, article, repo, etc.)."""
    id: str = Field(..., description="Unique source ID (e.g., SRC-001)")
    type: ResearchSourceType
    title: str
    url: Optional[str] = None
    authors: List[str] = Field(default_factory=list)
    publication_date: Optional[str] = None
    
    # For arXiv
    arxiv_id: Optional[str] = None
    
    # For GitHub
    github_repo: Optional[str] = None
    github_stars: Optional[int] = None
    
    # Content
    abstract: Optional[str] = None
    key_points: List[str] = Field(default_factory=list)
    
    # Relevance
    relevance_score: float = Field(0.0, description="0-1 relevance to query")
    relevance_notes: Optional[str] = None


class ResearchFinding(BaseModel):
    """A synthesized finding from research."""
    id: str = Field(..., description="Finding ID (e.g., FIND-001)")
    title: str
    summary: str
    details: str
    
    # Supporting sources
    source_ids: List[str] = Field(default_factory=list, description="IDs of supporting sources")
    
    # Classification
    category: str = Field(..., description="e.g., 'best_practice', 'algorithm', 'pattern', 'tool'")
    confidence: str = Field("medium", description="low, medium, high")
    
    # Applicability
    applicable_to: List[str] = Field(default_factory=list, description="Which requirements/components")
    considerations: List[str] = Field(default_factory=list, description="Caveats or considerations")
    
    # Recommendations
    recommendation: Optional[str] = None
    alternatives: List[str] = Field(default_factory=list)


class ResearchTopic(BaseModel):
    """A research topic/query."""
    id: str
    query: str = Field(..., description="The research question")
    context: Optional[str] = Field(None, description="Why this research is needed")
    
    # Search parameters
    search_sources: List[ResearchSourceType] = Field(
        default_factory=lambda: [ResearchSourceType.WEB, ResearchSourceType.ARXIV]
    )
    max_sources: int = 10
    
    # Results
    sources_found: List[ResearchSource] = Field(default_factory=list)
    findings: List[ResearchFinding] = Field(default_factory=list)
    
    # Status
    completed: bool = False
    searched_at: Optional[datetime] = None


class ResearchReport(BaseModel):
    """
    KURT's primary output: Complete research report.
    
    This model captures comprehensive research on technical approaches,
    best practices, and solutions relevant to the project.
    """
    # Report metadata
    title: str
    objective: str = Field(..., description="What this research aims to answer")
    requested_by: str = Field("Chloe", description="Which agent requested the research")
    
    # Topics researched
    topics: List[ResearchTopic] = Field(default_factory=list)
    
    # All sources (deduplicated)
    sources: List[ResearchSource] = Field(default_factory=list)
    
    # Synthesized findings
    findings: List[ResearchFinding] = Field(default_factory=list)
    
    # Executive summary
    executive_summary: str = Field(..., description="1-2 paragraph summary of key findings")
    
    # Recommendations
    recommendations: List[str] = Field(default_factory=list)
    
    # For Matt (architecture recommendations)
    architecture_implications: List[str] = Field(
        default_factory=list, 
        description="How findings should influence architecture"
    )
    
    # Technology suggestions
    suggested_technologies: List[str] = Field(default_factory=list)
    suggested_patterns: List[str] = Field(default_factory=list)
    
    # Risks and considerations
    risks_identified: List[str] = Field(default_factory=list)
    areas_needing_more_research: List[str] = Field(default_factory=list)
    
    # Metadata
    created_at: datetime = Field(default_factory=datetime.now)
    researcher: str = "Kurt"


# =============================================================================
# STRUCTURED RESEARCH QUERIES (for LLM structured output)
# =============================================================================

class ArxivSearchResult(BaseModel):
    """Structured arXiv search result."""
    arxiv_id: str
    title: str
    authors: List[str]
    abstract: str
    published_date: str
    categories: List[str] = Field(default_factory=list)
    relevance_explanation: str


class WebSearchResult(BaseModel):
    """Structured web search result."""
    title: str
    url: str
    snippet: str
    source_type: str = Field(..., description="blog, documentation, tutorial, forum, etc.")
    relevance_explanation: str


class GitHubSearchResult(BaseModel):
    """Structured GitHub search result."""
    repo_name: str
    owner: str
    url: str
    description: str
    stars: int
    language: str
    last_updated: str
    relevance_explanation: str


class ResearchSynthesis(BaseModel):
    """Structured synthesis of research results."""
    topic: str
    key_findings: List[str] = Field(..., description="3-5 key findings")
    best_practices: List[str] = Field(default_factory=list)
    recommended_approach: str
    alternatives: List[str] = Field(default_factory=list)
    considerations: List[str] = Field(default_factory=list)
    confidence_level: str = Field(..., description="low, medium, high")


class YouTubeSearchResult(BaseModel):
    """Structured YouTube search result."""
    video_id: str
    title: str
    channel: str
    description: str
    published_at: str
    url: str
    relevance_explanation: str


class FirecrawlResult(BaseModel):
    """Structured result from Firecrawl scraping."""
    url: str
    title: str
    content: str = Field(..., description="Extracted markdown content")
    source_type: str
