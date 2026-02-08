"""
Architecture Models - Matt's Design Outputs

These models capture system architecture designed by Matt.
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

from models.enums import ComponentType, DiagramType


class Component(BaseModel):
    """Represents a system component in the architecture."""
    id: str = Field(..., description="Unique component ID (e.g., COMP-001)")
    name: str
    type: ComponentType
    description: str
    technology_stack: List[str] = Field(default_factory=list)
    interfaces: List[str] = Field(default_factory=list, description="Exposed interfaces/APIs")
    dependencies: List[str] = Field(default_factory=list, description="Component IDs this depends on")
    related_requirements: List[str] = Field(default_factory=list, description="Requirement IDs this implements (e.g., REQ-001)")
    data_stores: List[str] = Field(default_factory=list, description="Data stores used")
    owner: Optional[str] = None
    notes: Optional[str] = None


class ArchitectureDiagram(BaseModel):
    """Represents a draw.io diagram artifact."""
    id: str
    name: str
    type: DiagramType
    description: str
    file_path: Optional[str] = Field(None, description="Path to .drawio file")
    drawio_xml: Optional[str] = Field(None, description="Raw draw.io XML content")
    components_shown: List[str] = Field(default_factory=list, description="Component IDs in diagram")
    created_at: datetime = Field(default_factory=datetime.now)
    version: str = "1.0"


class ArchitectureDecisionRecord(BaseModel):
    """ADR for documenting architectural decisions."""
    id: str = Field(..., description="ADR ID (e.g., ADR-001)")
    title: str
    status: str = Field("proposed", description="proposed, accepted, deprecated, superseded")
    context: str = Field(..., description="Why is this decision needed?")
    decision: str = Field(..., description="What was decided?")
    consequences: List[str] = Field(default_factory=list, description="Positive and negative outcomes")
    alternatives_considered: List[str] = Field(default_factory=list)
    related_requirements: List[str] = Field(default_factory=list)
    date: datetime = Field(default_factory=datetime.now)


class TechnologyStack(BaseModel):
    """Technology stack specification."""
    languages: List[str] = Field(default_factory=list)
    frameworks: List[str] = Field(default_factory=list)
    databases: List[str] = Field(default_factory=list)
    message_queues: List[str] = Field(default_factory=list)
    cloud_services: List[str] = Field(default_factory=list)
    dev_tools: List[str] = Field(default_factory=list)
    monitoring: List[str] = Field(default_factory=list)
    rationale: Optional[str] = None


class SystemState(BaseModel):
    """Represents either as-is or to-be system state."""
    description: str
    components: List[Component] = Field(default_factory=list)
    pain_points: List[str] = Field(default_factory=list, description="Issues with current state")
    capabilities: List[str] = Field(default_factory=list)
    diagram_id: Optional[str] = Field(None, description="Reference to architecture diagram")


class GapAnalysis(BaseModel):
    """Analysis of gaps between as-is and to-be states."""
    gap_description: str
    components_to_add: List[str] = Field(default_factory=list)
    components_to_modify: List[str] = Field(default_factory=list)
    components_to_remove: List[str] = Field(default_factory=list)
    migration_steps: List[str] = Field(default_factory=list)
    risks: List[str] = Field(default_factory=list)
    effort_estimate: Optional[str] = None


class InterfaceDefinition(BaseModel):
    """API or interface definition."""
    id: str
    name: str
    type: str = Field(..., description="REST, GraphQL, gRPC, WebSocket, etc.")
    endpoint: Optional[str] = None
    methods: List[str] = Field(default_factory=list)
    request_schema: Optional[Dict[str, Any]] = None
    response_schema: Optional[Dict[str, Any]] = None
    authentication: Optional[str] = None
    rate_limiting: Optional[str] = None


class ArchitectureArtifacts(BaseModel):
    """
    MATT's primary output: Complete architecture documentation.
    
    This model captures all architecture work products including
    diagrams, decisions, component specifications, and state analysis.
    """
    # Reference to requirements
    requirements_version: str = Field(..., description="Version of CustomerRequirements used")
    
    # Components
    components: List[Component] = Field(default_factory=list)
    
    # Diagrams (draw.io)
    diagrams: List[ArchitectureDiagram] = Field(default_factory=list)
    
    # Decisions
    architecture_decisions: List[ArchitectureDecisionRecord] = Field(default_factory=list)
    
    # Technology
    technology_stack: TechnologyStack = Field(default_factory=TechnologyStack)
    
    # State Analysis
    as_is_state: Optional[SystemState] = None
    to_be_state: Optional[SystemState] = None
    gap_analysis: Optional[GapAnalysis] = None
    
    # Interfaces
    interfaces: List[InterfaceDefinition] = Field(default_factory=list)
    
    # Data Model Overview
    data_entities: List[str] = Field(default_factory=list, description="Key data entities")
    data_model_notes: Optional[str] = None
    
    # Metadata
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    version: str = "1.0"
    architect: str = "Matt"
