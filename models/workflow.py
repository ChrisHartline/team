"""
Workflow Models - PDR Gate and Shared State

These models capture workflow state and the PDR approval process.
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

from models.enums import ReviewStatus
from models.inputs import CustomerRequirements, OpenQuestion
from models.architecture import ArchitectureArtifacts
from models.governance import GovernanceReview


class PDRApproval(BaseModel):
    """Approval decision for PDR gate."""
    decision: ReviewStatus
    approver: str
    comments: str
    conditions: List[str] = Field(default_factory=list, description="Conditions for approval")
    route_to: Optional[str] = Field(None, description="If rejected, route feedback to whom")
    decided_at: datetime = Field(default_factory=datetime.now)


class PDRPackage(BaseModel):
    """
    Preliminary Design Review Package.
    
    This is the gate document that must be approved by a human
    before proceeding from Pre-PDR to Post-PDR phase.
    """
    # Summary
    project_name: str
    pdr_version: str = "1.0"
    prepared_by: List[str] = Field(default_factory=lambda: ["Chloe", "Matt", "Tim"])
    
    # Included Artifacts
    requirements: CustomerRequirements
    architecture: ArchitectureArtifacts
    governance_review: GovernanceReview
    
    # Risk Assessment
    identified_risks: List[str] = Field(default_factory=list)
    risk_mitigation: List[str] = Field(default_factory=list)
    
    # Open Items
    open_questions: List[OpenQuestion] = Field(default_factory=list)
    blockers: List[str] = Field(default_factory=list)
    
    # Recommendation
    recommendation: str = Field("proceed", description="proceed, revise, or abort")
    rationale: str = ""
    
    # Approval
    approval: Optional[PDRApproval] = None
    
    # Metadata
    created_at: datetime = Field(default_factory=datetime.now)
    status: ReviewStatus = ReviewStatus.PENDING


class AgentState(BaseModel):
    """
    Shared state passed through the LangGraph workflow.
    
    This state is persistent across agent runs and contains
    all artifacts produced by the agent team.
    """
    # Phase tracking
    current_phase: str = "pre_pdr"
    
    # Pre-PDR artifacts
    requirements: Optional[CustomerRequirements] = None
    research: Optional[Dict[str, Any]] = None  # Kurt's research report
    architecture: Optional[ArchitectureArtifacts] = None
    pre_pdr_governance: Optional[GovernanceReview] = None
    
    # PDR Gate
    pdr_package: Optional[PDRPackage] = None
    pdr_approved: bool = False
    
    # Post-PDR artifacts
    code_artifacts: Dict[str, str] = Field(default_factory=dict, description="file_path: content")
    code_review: Optional[Dict[str, Any]] = None
    test_results: Optional[Dict[str, Any]] = None
    post_pdr_governance: Optional[GovernanceReview] = None
    documentation: Optional[Dict[str, Any]] = None
    deployment: Optional[Dict[str, Any]] = None
    
    # Supervision
    project_status: Optional[Dict[str, Any]] = None
    
    # Workflow control
    error: Optional[str] = None
    needs_human_input: bool = False
    human_input_request: Optional[str] = None
