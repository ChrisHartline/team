"""
Multi-Agent Development Team - Pydantic Models

This package contains all data models organized by category:
    - enums.py: Shared enumerations
    - inputs.py: Input/intake models (Chloe's requirements)
    - architecture.py: Architecture models (Matt's outputs)
    - governance.py: Governance/security models (Tim's outputs)
    - development.py: Development models (Paul, Roger, Jon)
    - documentation.py: Documentation models (Rick's structured docs)
    - deployment.py: Deployment models (Brad's outputs)
    - supervision.py: Project management models (Warren's outputs)
    - research.py: Research models (Kurt's outputs)
    - workflow.py: Workflow state and PDR gate models
"""

# Enums
from models.enums import (
    Priority,
    RequirementType,
    ComponentType,
    DiagramType,
    ReviewStatus,
    GovernanceImpact,
)

# Input models (Chloe)
from models.inputs import (
    Stakeholder,
    Requirement,
    UserStory,
    ProjectScope,
    Constraints,
    OpenQuestion,
    CustomerRequirements,
)

# Architecture models (Matt)
from models.architecture import (
    Component,
    ArchitectureDiagram,
    ArchitectureDecisionRecord,
    TechnologyStack,
    SystemState,
    GapAnalysis,
    InterfaceDefinition,
    ArchitectureArtifacts,
)

# Governance models (Tim)
from models.governance import (
    GovernanceFinding,
    GovernanceReview,
)

# Development models (Paul, Roger, Jon)
from models.development import (
    CodeReviewFinding,
    CodeReviewResult,
    TestCase,
    TestResults,
)

# Documentation models (Rick)
from models.documentation import (
    Document,
    DocumentationPackage,
    ReadmeSection,
    ReadmeDocument,
    APIEndpoint,
    APIDocument,
    UserGuideSection,
    UserGuideDocument,
    DeploymentStep,
    DeploymentRunbook,
)

# Deployment models (Brad)
from models.deployment import (
    DeploymentSpec,
)

# Supervision models (Warren)
from models.supervision import (
    AgentStatus,
    Escalation,
    ProjectStatus,
)

# Research models (Kurt)
from models.research import (
    ResearchSource,
    ResearchFinding,
    ResearchTopic,
    ResearchReport,
    ResearchSynthesis,
    ArxivSearchResult,
    WebSearchResult,
    GitHubSearchResult,
    YouTubeSearchResult,
    FirecrawlResult,
)

# Workflow models
from models.workflow import (
    PDRApproval,
    PDRPackage,
    AgentState,
)

# Traceability models (cross-walk)
from models.traceability import (
    TraceLink,
    Capability,
    RequirementTrace,
    TraceabilityMatrix,
    VerificationRecord,
)
