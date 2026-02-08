"""
Documentation Models - Rick's Structured Document Outputs

These models define structured templates for documentation generation.
"""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


# =============================================================================
# BASIC DOCUMENT MODELS
# =============================================================================

class Document(BaseModel):
    """Individual documentation artifact."""
    id: str
    title: str
    type: str = Field(..., description="readme, api_docs, user_guide, runbook, etc.")
    file_path: str
    content_summary: Optional[str] = None
    version: str = "1.0"
    created_at: datetime = Field(default_factory=datetime.now)


class DocumentationPackage(BaseModel):
    """
    RICK's output: Customer-facing documentation.
    """
    documents: List[Document] = Field(default_factory=list)
    
    # Standard docs
    readme_path: Optional[str] = None
    api_docs_path: Optional[str] = None
    user_guide_path: Optional[str] = None
    deployment_runbook_path: Optional[str] = None
    
    # Status
    complete: bool = False
    notes: Optional[str] = None
    
    created_at: datetime = Field(default_factory=datetime.now)
    author: str = "Rick"


# =============================================================================
# STRUCTURED README
# =============================================================================

class ReadmeSection(BaseModel):
    """A section in the README."""
    heading: str = Field(..., description="Section heading (e.g., 'Getting Started')")
    content: str = Field(..., description="Section content in plain text")


class ReadmeDocument(BaseModel):
    """Structured README document for LLM generation."""
    project_name: str
    tagline: str = Field(..., description="One-line project description")
    overview: str = Field(..., description="2-3 sentence project overview")
    
    # Installation
    prerequisites: List[str] = Field(default_factory=list, description="Required software/tools")
    install_commands: List[str] = Field(default_factory=list, description="Shell commands to install")
    
    # Usage
    run_command: str = Field(..., description="Command to run the application")
    usage_examples: List[str] = Field(default_factory=list, description="Example usage commands")
    
    # Configuration
    env_variables: List[str] = Field(default_factory=list, description="Required environment variables")
    
    # Additional sections
    additional_sections: List[ReadmeSection] = Field(default_factory=list)
    
    # Metadata
    license: str = "MIT"
    author: str = "Development Team"


# =============================================================================
# STRUCTURED API DOCUMENTATION
# =============================================================================

class APIEndpoint(BaseModel):
    """Structured API endpoint documentation."""
    method: str = Field(..., description="HTTP method (GET, POST, PUT, DELETE)")
    path: str = Field(..., description="URL path (e.g., /api/users)")
    summary: str = Field(..., description="One-line description")
    description: str = Field(..., description="Detailed description")
    
    # Request
    request_body_description: Optional[str] = None
    request_body_example: Optional[str] = None
    query_parameters: List[str] = Field(default_factory=list, description="Query params as 'name: description'")
    path_parameters: List[str] = Field(default_factory=list, description="Path params as 'name: description'")
    
    # Response
    success_response_code: int = 200
    success_response_description: str = "Success"
    success_response_example: Optional[str] = None
    error_responses: List[str] = Field(default_factory=list, description="Error codes and descriptions")
    
    # Auth
    requires_auth: bool = False
    auth_type: Optional[str] = None


class APIDocument(BaseModel):
    """Structured API documentation for LLM generation."""
    api_title: str
    api_version: str = "1.0.0"
    base_url: str = Field(..., description="Base URL (e.g., https://api.example.com)")
    description: str
    
    # Authentication
    auth_description: str = Field("No authentication required", description="How to authenticate")
    
    # Endpoints
    endpoints: List[APIEndpoint] = Field(default_factory=list)
    
    # Common responses
    common_error_codes: List[str] = Field(default_factory=list, description="Common error codes")


# =============================================================================
# STRUCTURED USER GUIDE
# =============================================================================

class UserGuideSection(BaseModel):
    """A section in the user guide."""
    title: str
    content: str = Field(..., description="Section content as plain text")
    steps: List[str] = Field(default_factory=list, description="Step-by-step instructions")


class UserGuideDocument(BaseModel):
    """Structured user guide document for LLM generation."""
    title: str
    introduction: str
    target_audience: str = Field(..., description="Who this guide is for")
    
    sections: List[UserGuideSection] = Field(default_factory=list)
    
    # FAQ
    faq: List[str] = Field(default_factory=list, description="FAQ items as 'Q: ... A: ...'")
    
    # Troubleshooting
    troubleshooting: List[str] = Field(default_factory=list, description="Common issues and solutions")


# =============================================================================
# STRUCTURED DEPLOYMENT RUNBOOK
# =============================================================================

class DeploymentStep(BaseModel):
    """A deployment step."""
    step_number: int
    title: str
    description: str
    commands: List[str] = Field(default_factory=list)
    notes: Optional[str] = None


class DeploymentRunbook(BaseModel):
    """Structured deployment runbook for LLM generation."""
    title: str
    target_environment: str = Field(..., description="development, staging, production")
    
    # Prerequisites
    prerequisites: List[str] = Field(default_factory=list)
    
    # Steps
    deployment_steps: List[DeploymentStep] = Field(default_factory=list)
    
    # Verification
    verification_steps: List[str] = Field(default_factory=list, description="How to verify success")
    
    # Rollback
    rollback_steps: List[str] = Field(default_factory=list, description="How to rollback")
    
    # Contacts
    escalation_contacts: List[str] = Field(default_factory=list, description="Who to contact")
