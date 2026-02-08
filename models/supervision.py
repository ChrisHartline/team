"""
Supervision Models - Warren's Project Management Outputs

These models capture project status and escalation tracking from Warren.
"""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field

from models.enums import Priority


class AgentStatus(BaseModel):
    """Status of an individual agent."""
    agent_name: str
    current_phase: str
    status: str = Field(..., description="idle, working, blocked, complete, error")
    last_activity: Optional[datetime] = None
    current_task: Optional[str] = None
    blockers: List[str] = Field(default_factory=list)


class Escalation(BaseModel):
    """Escalation from an agent to Warren."""
    id: str
    from_agent: str
    severity: Priority
    title: str
    description: str
    requires_human: bool = False
    recommended_action: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.now)
    resolved: bool = False
    resolution: Optional[str] = None


class ProjectStatus(BaseModel):
    """
    WARREN's view: Overall project status and coordination.
    """
    project_name: str
    current_phase: str = Field(..., description="pre_pdr, pdr_review, post_pdr, complete")
    
    # Agent Status
    agent_statuses: List[AgentStatus] = Field(default_factory=list)
    
    # Escalations
    escalations: List[Escalation] = Field(default_factory=list)
    pending_escalations: int = 0
    
    # Progress
    milestones_completed: List[str] = Field(default_factory=list)
    next_milestone: Optional[str] = None
    blockers: List[str] = Field(default_factory=list)
    
    # Summary
    health: str = Field("green", description="green, yellow, red")
    summary: str = ""
    
    last_updated: datetime = Field(default_factory=datetime.now)
    pm: str = "Warren"
