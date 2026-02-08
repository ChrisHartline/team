"""
Shared Enumerations for Multi-Agent Development Team
"""

from enum import Enum


class Priority(str, Enum):
    """Priority levels for requirements and issues."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class RequirementType(str, Enum):
    """Types of requirements."""
    FUNCTIONAL = "functional"
    NON_FUNCTIONAL = "non_functional"
    CONSTRAINT = "constraint"
    ASSUMPTION = "assumption"


class ComponentType(str, Enum):
    """Types of system components."""
    SOFTWARE = "software"
    HARDWARE = "hardware"
    HYBRID = "hybrid"
    EXTERNAL_SERVICE = "external_service"
    DATA_STORE = "data_store"


class DiagramType(str, Enum):
    """Types of architecture diagrams (draw.io compatible)."""
    CONTEXT = "context"           # System in its environment
    CONTAINER = "container"       # High-level containers/services
    COMPONENT = "component"       # Detailed component breakdown
    DEPLOYMENT = "deployment"     # Infrastructure/deployment topology
    DATA_FLOW = "data_flow"       # Data movement through system
    SEQUENCE = "sequence"         # Interaction sequences
    STATE = "state"              # State transitions


class ReviewStatus(str, Enum):
    """Status of reviews and approvals."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    APPROVED = "approved"
    REJECTED = "rejected"
    NEEDS_REVISION = "needs_revision"


class GovernanceImpact(str, Enum):
    """Impact level of governance findings."""
    BLOCKER = "blocker"           # Cannot proceed without resolution
    MAJOR = "major"               # Significant issue, needs attention
    MINOR = "minor"               # Small issue, can proceed with plan
    INFORMATIONAL = "informational"  # FYI, no action required


class ResearchSourceType(str, Enum):
    """Types of research sources."""
    ARXIV = "arxiv"
    WEB = "web"
    GITHUB = "github"
    BLOG = "blog"
    DOCUMENTATION = "documentation"
    ACADEMIC = "academic"
    YOUTUBE = "youtube"
    VIDEO = "video"
