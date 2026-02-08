"""
Traceability Models - Requirements to Capabilities Cross-Walk

This module provides structured traceability from:
  Requirements → Components → Code → Tests → Capabilities
"""

from datetime import datetime
from typing import Optional, List, Dict
from pydantic import BaseModel, Field

from models.enums import Priority


class TraceLink(BaseModel):
    """A single trace link between artifacts."""
    source_type: str = Field(..., description="requirement, component, code, test")
    source_id: str
    target_type: str
    target_id: str
    link_type: str = Field("implements", description="implements, verifies, derives, satisfies")
    rationale: Optional[str] = None


class Capability(BaseModel):
    """
    A delivered capability - what the user actually gets.
    Maps to one or more requirements that together deliver this capability.
    """
    id: str = Field(..., description="CAP-001, CAP-002, etc.")
    name: str
    description: str
    status: str = Field("planned", description="planned, in_progress, delivered, verified")
    
    # What requirements does this capability satisfy?
    requirement_ids: List[str] = Field(default_factory=list)
    
    # What components implement this capability?
    component_ids: List[str] = Field(default_factory=list)
    
    # What tests verify this capability?
    test_ids: List[str] = Field(default_factory=list)
    
    # Business value
    priority: Priority = Priority.MEDIUM
    stakeholder: Optional[str] = None


class RequirementTrace(BaseModel):
    """
    Full trace for a single requirement.
    Shows everything downstream from this requirement.
    """
    requirement_id: str
    requirement_title: str
    
    # What components implement this requirement?
    components: List[Dict[str, str]] = Field(
        default_factory=list,
        description="[{id, name, status}]"
    )
    
    # What code files implement this requirement?
    code_files: List[str] = Field(default_factory=list)
    
    # What tests verify this requirement?
    tests: List[Dict[str, str]] = Field(
        default_factory=list,
        description="[{id, name, status}]"
    )
    
    # What capabilities does this requirement contribute to?
    capabilities: List[str] = Field(default_factory=list)
    
    # Coverage status
    has_architecture: bool = False
    has_implementation: bool = False
    has_tests: bool = False
    is_verified: bool = False


class TraceabilityMatrix(BaseModel):
    """
    Complete traceability matrix for the project.
    
    This is the "cross-walk" document that shows:
    - Every requirement and what implements/tests it
    - Every capability and what requirements/components deliver it
    - Coverage gaps (requirements without tests, etc.)
    """
    project_name: str
    generated_at: datetime = Field(default_factory=datetime.now)
    
    # All trace links
    links: List[TraceLink] = Field(default_factory=list)
    
    # Per-requirement traces
    requirement_traces: List[RequirementTrace] = Field(default_factory=list)
    
    # Capabilities delivered
    capabilities: List[Capability] = Field(default_factory=list)
    
    # Coverage summary
    total_requirements: int = 0
    requirements_with_architecture: int = 0
    requirements_with_implementation: int = 0
    requirements_with_tests: int = 0
    requirements_verified: int = 0
    
    # Gaps
    untraceable_requirements: List[str] = Field(
        default_factory=list,
        description="Requirement IDs with no downstream artifacts"
    )
    orphan_components: List[str] = Field(
        default_factory=list,
        description="Component IDs with no upstream requirements"
    )
    untested_requirements: List[str] = Field(
        default_factory=list,
        description="Requirement IDs with no test coverage"
    )

    def calculate_coverage(self) -> Dict[str, float]:
        """Calculate coverage percentages."""
        if self.total_requirements == 0:
            return {
                "architecture_coverage": 0.0,
                "implementation_coverage": 0.0,
                "test_coverage": 0.0,
                "verification_coverage": 0.0,
            }
        
        return {
            "architecture_coverage": self.requirements_with_architecture / self.total_requirements * 100,
            "implementation_coverage": self.requirements_with_implementation / self.total_requirements * 100,
            "test_coverage": self.requirements_with_tests / self.total_requirements * 100,
            "verification_coverage": self.requirements_verified / self.total_requirements * 100,
        }


class VerificationRecord(BaseModel):
    """
    Record of verification that a requirement has been satisfied.
    This is evidence that the cross-walk is complete for a requirement.
    """
    requirement_id: str
    verified_by: str = Field(..., description="test, review, demo, inspection")
    verified_at: datetime = Field(default_factory=datetime.now)
    evidence: str = Field(..., description="Test ID, review notes, etc.")
    verifier: str = Field("Jon", description="Who verified - Jon for tests, Roger for reviews")
    status: str = Field("passed", description="passed, failed, partial")
    notes: Optional[str] = None
