"""
Governance Models - Tim's Security/Compliance Outputs

These models capture governance and security review outputs from Tim.
"""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field

from models.enums import GovernanceImpact, ReviewStatus


class GovernanceFinding(BaseModel):
    """Individual finding from governance review."""
    id: str = Field(..., description="Finding ID (e.g., GOV-001)")
    title: str
    description: str
    policy_reference: str = Field(..., description="Reference to violated policy/guideline")
    impact: GovernanceImpact
    affected_requirements: List[str] = Field(default_factory=list)
    affected_components: List[str] = Field(default_factory=list)
    recommendation: str
    remediation_effort: Optional[str] = None
    escalate_to_chloe: bool = Field(False, description="True if requires requirements change")


class GovernanceReview(BaseModel):
    """
    TIM's output: Governance and security review results.
    
    Used in both Pre-PDR (requirements/architecture review) and
    Post-PDR (code/deployment review) phases.
    """
    review_phase: str = Field(..., description="pre_pdr or post_pdr")
    reviewed_artifacts: List[str] = Field(default_factory=list, description="What was reviewed")
    
    # Findings
    findings: List[GovernanceFinding] = Field(default_factory=list)
    
    # Summary
    blocker_count: int = 0
    major_count: int = 0
    minor_count: int = 0
    
    # Overall Assessment
    overall_status: ReviewStatus = ReviewStatus.PENDING
    can_proceed: bool = Field(False, description="True if no blockers")
    summary: str = ""
    
    # Metadata
    reviewed_at: datetime = Field(default_factory=datetime.now)
    reviewer: str = "Tim"
