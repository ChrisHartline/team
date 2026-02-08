"""
Input Models - Chloe's Requirements Intake

These models capture customer/stakeholder requirements gathered by Chloe.
"""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field

from models.enums import Priority, RequirementType


class Stakeholder(BaseModel):
    """Represents a project stakeholder."""
    name: str
    role: str
    email: Optional[str] = None
    is_decision_maker: bool = False
    is_primary_contact: bool = False


class Requirement(BaseModel):
    """Individual requirement captured by Chloe."""
    id: str = Field(..., description="Unique requirement ID (e.g., REQ-001)")
    title: str
    description: str
    type: RequirementType
    priority: Priority
    acceptance_criteria: List[str] = Field(default_factory=list)
    source: Optional[str] = Field(None, description="Who requested this")
    dependencies: List[str] = Field(default_factory=list, description="IDs of dependent requirements")
    notes: Optional[str] = None


class UserStory(BaseModel):
    """User story in standard format."""
    id: str = Field(..., description="Unique story ID (e.g., US-001)")
    as_a: str = Field(..., description="User role")
    i_want: str = Field(..., description="Desired action")
    so_that: str = Field(..., description="Business value")
    acceptance_criteria: List[str] = Field(default_factory=list)
    priority: Priority = Priority.MEDIUM
    related_requirements: List[str] = Field(default_factory=list)


class ProjectScope(BaseModel):
    """Defines project boundaries."""
    in_scope: List[str] = Field(default_factory=list)
    out_of_scope: List[str] = Field(default_factory=list)
    future_considerations: List[str] = Field(default_factory=list)


class Constraints(BaseModel):
    """Project constraints identified during requirements gathering."""
    technology: List[str] = Field(default_factory=list, description="Tech stack limitations")
    budget: Optional[str] = None
    timeline: Optional[str] = None
    resources: List[str] = Field(default_factory=list)
    regulatory: List[str] = Field(default_factory=list, description="Compliance requirements")
    other: List[str] = Field(default_factory=list)


class OpenQuestion(BaseModel):
    """Unresolved question requiring clarification."""
    id: str
    question: str
    context: Optional[str] = None
    assigned_to: Optional[str] = None
    priority: Priority = Priority.MEDIUM
    created_at: datetime = Field(default_factory=datetime.now)
    resolved: bool = False
    resolution: Optional[str] = None


class CustomerRequirements(BaseModel):
    """
    CHLOE's primary output: Complete requirements intake form.
    
    This model captures everything Chloe gathers from customer interactions,
    including project overview, requirements, constraints, and scope.
    """
    # Project Overview
    project_name: str
    project_description: str
    business_objectives: List[str] = Field(default_factory=list)
    
    # Stakeholders
    stakeholders: List[Stakeholder] = Field(default_factory=list)
    
    # Requirements
    requirements: List[Requirement] = Field(default_factory=list)
    user_stories: List[UserStory] = Field(default_factory=list)
    
    # Scope & Constraints
    scope: ProjectScope = Field(default_factory=ProjectScope)
    constraints: Constraints = Field(default_factory=Constraints)
    
    # Dependencies & Assumptions
    external_dependencies: List[str] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)
    
    # Integration Requirements
    integration_points: List[str] = Field(default_factory=list, 
                                          description="External systems to integrate with")
    
    # Open Items
    open_questions: List[OpenQuestion] = Field(default_factory=list)
    
    # Metadata
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    version: str = "1.0"
    status: str = "draft"
    
    class Config:
        json_schema_extra = {
            "example": {
                "project_name": "Customer Portal API",
                "project_description": "REST API for customer self-service portal",
                "business_objectives": [
                    "Reduce support tickets by 30%",
                    "Enable 24/7 customer self-service"
                ]
            }
        }
