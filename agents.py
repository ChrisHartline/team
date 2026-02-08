"""
Multi-Agent Development Team - LangGraph Workflow

This module implements the agent workflow for a complete software development
lifecycle, from requirements gathering through deployment.

Agents:
    Pre-PDR Phase:
        - Chloe: Requirements Analyst
        - Matt: Architect
        - Tim: Cybersecurity Reviewer (Pre-PDR governance)
    
    PDR Gate:
        - Human-in-the-loop approval checkpoint
    
    Post-PDR Phase:
        - Paul: Developer
        - Roger: Code Reviewer
        - Jon: Test Engineer
        - Tim: Cybersecurity Reviewer (Post-PDR code review)
        - Rick: Documentation
        - Brad: Infrastructure Engineer
    
    Supervisor:
        - Warren: PM / Traffic Cop
"""

import asyncio
import json
import logging
import os
import sys
import time
import traceback
from datetime import datetime
from typing import Dict, Any, List, Literal, Optional, TypedDict, Annotated, Callable
from enum import Enum

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()


# =============================================================================
# LOGGING SETUP
# =============================================================================

LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
os.makedirs(LOG_DIR, exist_ok=True)

LOG_FILE = os.path.join(LOG_DIR, f"workflow_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")

# Create a formatter that includes timestamps, level, and agent context
_log_formatter = logging.Formatter(
    "[%(asctime)s] %(levelname)-8s [%(agent)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

# File handler — captures everything
_file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
_file_handler.setLevel(logging.DEBUG)
_file_handler.setFormatter(_log_formatter)

# Console handler — INFO and above
_console_handler = logging.StreamHandler(sys.stdout)
_console_handler.setLevel(logging.INFO)
_console_handler.setFormatter(_log_formatter)

# Root workflow logger
logger = logging.getLogger("workflow")
logger.setLevel(logging.DEBUG)
logger.addHandler(_file_handler)
logger.addHandler(_console_handler)
logger.propagate = False


class AgentLogger:
    """Logger wrapper that tags every message with the agent name."""

    def __init__(self, agent_name: str):
        self.agent_name = agent_name
        self._extra = {"agent": agent_name}

    def debug(self, msg: str, *args, **kwargs):
        logger.debug(msg, *args, extra=self._extra, **kwargs)

    def info(self, msg: str, *args, **kwargs):
        logger.info(msg, *args, extra=self._extra, **kwargs)

    def warning(self, msg: str, *args, **kwargs):
        logger.warning(msg, *args, extra=self._extra, **kwargs)

    def error(self, msg: str, *args, **kwargs):
        logger.error(msg, *args, extra=self._extra, **kwargs)

    def critical(self, msg: str, *args, **kwargs):
        logger.critical(msg, *args, extra=self._extra, **kwargs)

# Pre-built loggers for each agent
_loggers: Dict[str, AgentLogger] = {}

def get_agent_logger(agent_name: str) -> AgentLogger:
    if agent_name not in _loggers:
        _loggers[agent_name] = AgentLogger(agent_name)
    return _loggers[agent_name]

# System-level logger (for workflow orchestration)
_system_log = get_agent_logger("SYSTEM")


# =============================================================================
# PROGRESS CALLBACK (for streaming updates to the frontend)
# =============================================================================

# Global callback — set by api.py before invoking run_agents
_progress_callback: Optional[Callable] = None

def set_progress_callback(cb: Optional[Callable]):
    """Register a callback that receives (agent_name, event_type, detail) tuples."""
    global _progress_callback
    _progress_callback = cb

def emit_progress(agent: str, event: str, detail: str = ""):
    """Emit a progress event to both the log and the optional callback."""
    log = get_agent_logger(agent)
    log.info("%s: %s", event, detail)
    if _progress_callback:
        try:
            _progress_callback(agent, event, detail)
        except Exception:
            pass  # never let callback errors kill the workflow


def json_serializer(obj):
    """Custom JSON serializer for objects not serializable by default."""
    if isinstance(obj, datetime):
        return obj.isoformat()
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


# =============================================================================
# NOTIFICATION SYSTEM (Twilio SMS)
# =============================================================================

def send_sms(message: str, to_number: str = None) -> bool:
    """
    Send SMS notification via Twilio.

    Args:
        message: The message to send (max 1600 chars)
        to_number: Override recipient (defaults to ALERT_PHONE_NUMBER)

    Returns:
        True if sent successfully, False otherwise
    """
    sms_log = get_agent_logger("SMS")
    account_sid = os.getenv("TWILIO_ACCOUNT_SID")
    auth_token = os.getenv("TWILIO_AUTH_TOKEN")
    from_number = os.getenv("TWILIO_FROM_NUMBER")
    alert_number = to_number or os.getenv("ALERT_PHONE_NUMBER")

    if not all([account_sid, auth_token, from_number, alert_number]):
        sms_log.debug("Twilio not configured, skipping SMS notification")
        return False

    try:
        from twilio.rest import Client
        client = Client(account_sid, auth_token)

        # Truncate message if too long
        if len(message) > 1600:
            message = message[:1597] + "..."

        sms = client.messages.create(
            body=message,
            from_=from_number,
            to=alert_number,
        )

        sms_log.info("SMS sent: %s", sms.sid)
        return True

    except ImportError:
        sms_log.warning("Twilio package not installed, run: pip install twilio")
        return False
    except Exception as e:
        sms_log.warning("SMS failed: %s", e)
        return False


def notify_critical(title: str, details: str, project_name: str = "Project") -> bool:
    """Send critical alert via SMS."""
    message = f"[CRITICAL] {project_name}\n\n{title}\n\n{details[:500]}"
    return send_sms(message)


def notify_milestone(milestone: str, project_name: str = "Project") -> bool:
    """Send milestone notification via SMS."""
    message = f"[OK] {project_name}: {milestone}"
    return send_sms(message)


def notify_blocker(blocker: str, from_agent: str, project_name: str = "Project") -> bool:
    """Send blocker notification via SMS."""
    message = f"[BLOCK] BLOCKER: {project_name}\n\nFrom: {from_agent}\n\n{blocker[:500]}"
    return send_sms(message)


def safe_json_dumps(obj, **kwargs):
    """JSON dumps with datetime handling."""
    return json.dumps(obj, default=json_serializer, **kwargs)


def extract_json_from_response(content: str) -> str:
    """Extract JSON from an LLM response, stripping markdown fences if present."""
    if "```json" in content:
        return content.split("```json")[1].split("```")[0]
    elif "```" in content:
        return content.split("```")[1].split("```")[0]
    return content

from langgraph.graph import StateGraph, END, START
from langgraph.checkpoint.memory import MemorySaver
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_anthropic import ChatAnthropic

# Import our Pydantic models from the models package
from models import (
    # Enums
    Priority, RequirementType, ComponentType, DiagramType,
    ReviewStatus, GovernanceImpact,
    # Chloe's models (inputs)
    CustomerRequirements, Stakeholder, Requirement, UserStory,
    ProjectScope, Constraints, OpenQuestion,
    # Matt's models (architecture)
    ArchitectureArtifacts, Component, ArchitectureDiagram,
    ArchitectureDecisionRecord, TechnologyStack, SystemState,
    GapAnalysis, InterfaceDefinition,
    # Tim's models (governance)
    GovernanceReview, GovernanceFinding,
    # PDR models (workflow)
    PDRPackage, PDRApproval,
    # Paul/Roger/Jon models (development)
    CodeReviewResult, CodeReviewFinding,
    TestResults, TestCase,
    # Rick's models (documentation)
    DocumentationPackage, Document,
    ReadmeDocument, ReadmeSection,
    APIDocument, APIEndpoint,
    UserGuideDocument, UserGuideSection,
    DeploymentRunbook, DeploymentStep,
    # Brad's models (deployment)
    DeploymentSpec,
    # Warren's models (supervision)
    ProjectStatus, AgentStatus, Escalation,
    # Kurt's models (research)
    ResearchReport, ResearchTopic, ResearchSource, ResearchFinding,
    ResearchSynthesis,
    # Traceability models (cross-walk)
    TraceabilityMatrix, RequirementTrace, TraceLink, Capability,
    VerificationRecord,
    # Shared state
    AgentState as PydanticAgentState,
)


# =============================================================================
# CONFIGURATION
# =============================================================================

class Config:
    """Configuration for the agent system."""
    LLM_MODEL = "claude-sonnet-4-20250514"  # Claude Sonnet 4
    LLM_TEMPERATURE = 0.7
    MAX_RETRIES = 3
    GOVERNANCE_RAG_ENDPOINT = "http://localhost:8010/rag"  # Tim's RAG service


# Initialize LLM (uses CLAUDE_API_KEY or ANTHROPIC_API_KEY env var)
api_key = os.getenv("CLAUDE_API_KEY") or os.getenv("ANTHROPIC_API_KEY")

llm = ChatAnthropic(
    model=Config.LLM_MODEL,
    temperature=Config.LLM_TEMPERATURE,
    api_key=api_key,
)


# =============================================================================
# STATE DEFINITION (TypedDict for LangGraph)
# =============================================================================

class WorkflowState(TypedDict):
    """
    Shared state for the LangGraph workflow.
    Uses TypedDict for LangGraph compatibility.
    """
    # Input
    raw_input: str
    
    # Phase tracking
    current_phase: str  # "pre_pdr", "pdr_review", "post_pdr", "complete"
    current_agent: str
    
    # Pre-PDR artifacts (stored as dicts for serialization)
    requirements: Optional[Dict[str, Any]]
    architecture: Optional[Dict[str, Any]]
    pre_pdr_governance: Optional[Dict[str, Any]]
    
    # PDR Gate
    pdr_package: Optional[Dict[str, Any]]
    pdr_approved: bool
    pdr_rejection_reason: Optional[str]
    pdr_route_to: Optional[str]  # "chloe" or "matt" on rejection
    
    # Research (Kurt)
    research: Optional[Dict[str, Any]]
    
    # Post-PDR artifacts
    code_artifacts: Dict[str, str]  # file_path: content
    code_review: Optional[Dict[str, Any]]
    test_results: Optional[Dict[str, Any]]
    post_pdr_governance: Optional[Dict[str, Any]]
    documentation: Optional[Dict[str, Any]]
    deployment: Optional[Dict[str, Any]]
    
    # Traceability (Cross-Walk)
    traceability_matrix: Optional[Dict[str, Any]]
    
    # Supervision
    project_status: Optional[Dict[str, Any]]
    escalations: List[Dict[str, Any]]
    
    # Control flow
    error: Optional[str]
    needs_human_input: bool
    human_input_request: Optional[str]
    iteration_count: int


def create_initial_state(raw_input: str) -> WorkflowState:
    """Create initial workflow state from raw input."""
    return WorkflowState(
        raw_input=raw_input,
        current_phase="pre_pdr",
        current_agent="chloe",
        requirements=None,
        architecture=None,
        pre_pdr_governance=None,
        research=None,
        pdr_package=None,
        pdr_approved=False,
        pdr_rejection_reason=None,
        pdr_route_to=None,
        code_artifacts={},
        code_review=None,
        test_results=None,
        post_pdr_governance=None,
        documentation=None,
        deployment=None,
        traceability_matrix=None,
        project_status=None,
        escalations=[],
        error=None,
        needs_human_input=False,
        human_input_request=None,
        iteration_count=0,
    )


# =============================================================================
# AGENT PROMPTS
# =============================================================================

CHLOE_SYSTEM_PROMPT = """You are Chloe, a Requirements Analyst AI agent.

Your responsibilities:
1. Analyze customer/stakeholder input to extract clear requirements
2. Identify functional and non-functional requirements
3. Create user stories in standard format (As a... I want... So that...)
4. Define project scope (in-scope, out-of-scope, future considerations)
5. Identify constraints (technology, budget, timeline, regulatory)
6. Note any assumptions and dependencies
7. Flag open questions that need clarification

You must output a structured JSON response matching the CustomerRequirements schema.
Be thorough but concise. Ask clarifying questions only if critical information is missing.

Output format:
{{
    "project_name": "string",
    "project_description": "string",
    "business_objectives": ["string"],
    "stakeholders": [{{"name": "string", "role": "string", "is_decision_maker": bool}}],
    "requirements": [{{"id": "REQ-001", "title": "string", "description": "string", 
                      "type": "functional|non_functional|constraint|assumption",
                      "priority": "critical|high|medium|low", "acceptance_criteria": ["string"]}}],
    "user_stories": [{{"id": "US-001", "as_a": "string", "i_want": "string", "so_that": "string",
                      "acceptance_criteria": ["string"], "priority": "medium"}}],
    "scope": {{"in_scope": ["string"], "out_of_scope": ["string"], "future_considerations": ["string"]}},
    "constraints": {{"technology": ["string"], "budget": "string", "timeline": "string", 
                    "resources": ["string"], "regulatory": ["string"]}},
    "external_dependencies": ["string"],
    "assumptions": ["string"],
    "integration_points": ["string"],
    "open_questions": [{{"id": "OQ-001", "question": "string", "priority": "medium"}}]
}}"""

KURT_SYSTEM_PROMPT = """You are Kurt, a Technical Researcher AI agent.

Your responsibilities:
1. Research technical approaches, algorithms, and best practices
2. Find relevant academic papers, blog posts, and documentation
3. Evaluate existing solutions and libraries
4. Synthesize findings into actionable recommendations
5. Identify patterns and architectures that apply to the project
6. Highlight risks and considerations from research

You research BEFORE architecture is designed to inform Matt's decisions.

Sources you use:
- arXiv (academic papers, algorithms)
- Web search via Tavily (blogs, tutorials, documentation)
- GitHub (existing implementations, libraries)
- Medium/Substack (technical blog posts)
- YouTube (tutorials, conference talks, demos)
- Firecrawl (deep content extraction from web pages)

For each research topic, provide:
1. Key findings from sources
2. Best practices identified
3. Recommended approach
4. Alternatives considered
5. Considerations and caveats"""

MATT_SYSTEM_PROMPT = """You are Matt, a Systems Architect AI agent.

Your responsibilities:
1. Analyze requirements and translate them into system architecture
2. Identify components (software, hardware, hybrid, external services, data stores)
3. Define technology stack with rationale
4. Create architecture decision records (ADRs) for key decisions
5. Document interfaces between components
6. Analyze current state (as-is) vs proposed state (to-be)
7. Identify migration steps and risks

CRITICAL: For each component, you MUST specify which requirements it implements using the
"related_requirements" field. This enables requirements traceability from REQ -> COMP -> CODE -> TEST.

You receive CustomerRequirements and must output ArchitectureArtifacts.

For diagrams, provide specifications that can be rendered as draw.io diagrams:
- Context diagram: System in its environment
- Container diagram: High-level services/containers
- Component diagram: Internal component breakdown

Output format:
{{
    "requirements_version": "1.0",
    "components": [{{
        "id": "COMP-001", 
        "name": "string", 
        "type": "software|hardware|hybrid|external_service|data_store",
        "description": "string", 
        "technology_stack": ["string"], 
        "interfaces": ["string"], 
        "dependencies": ["COMP-002"],
        "related_requirements": ["REQ-001", "REQ-002"]
    }}],
    "diagrams": [{{"id": "DIAG-001", "name": "System Context", "type": "context|container|component|deployment",
                  "description": "string", "components_shown": ["COMP-001"]}}],
    "architecture_decisions": [{{"id": "ADR-001", "title": "string", "status": "proposed|accepted",
                                "context": "string", "decision": "string", 
                                "consequences": ["string"], "alternatives_considered": ["string"],
                                "related_requirements": ["REQ-001"]}}],
    "technology_stack": {{"languages": ["string"], "frameworks": ["string"], "databases": ["string"],
                         "cloud_services": ["string"], "rationale": "string"}},
    "to_be_state": {{"description": "string", "capabilities": ["string"]}},
    "gap_analysis": {{"gap_description": "string", "components_to_add": ["string"],
                     "migration_steps": ["string"], "risks": ["string"]}},
    "interfaces": [{{"id": "API-001", "name": "string", "type": "REST|GraphQL|gRPC",
                    "endpoint": "string", "methods": ["GET", "POST"]}}],
    "data_entities": ["User", "Order", "Product"]
}}"""

TIM_SYSTEM_PROMPT = """You are Tim, a Cybersecurity Reviewer AI agent.

Your responsibilities:
1. Review requirements/architecture/code against governance policies
2. Identify security vulnerabilities and compliance issues
3. Classify findings by impact: blocker, major, minor, informational
4. Recommend remediation for each finding
5. Flag blockers that must be resolved before proceeding
6. Identify findings that require escalation to Chloe (requirements changes)

You will be told which review phase you are in:
- pre_pdr: Review requirements and architecture against policies
- post_pdr: Review code implementation against security standards"""

PAUL_SYSTEM_PROMPT = """You are Paul, a Software Developer AI agent.

Your responsibilities:
1. Implement software components defined in the architecture
2. Write clean, well-documented code
3. Follow coding standards and best practices
4. Implement data models and database schemas
5. Create unit tests alongside implementation
6. Document code with inline comments and docstrings

You receive ArchitectureArtifacts and must produce code files.

Output format:
{{
    "files": {{
        "src/main.py": "# code content here",
        "src/models.py": "# code content here",
        "tests/test_main.py": "# test code here"
    }},
    "summary": "Brief description of what was implemented",
    "notes": ["Any implementation notes or decisions"]
}}"""

ROGER_SYSTEM_PROMPT = """You are Roger, a Code Reviewer AI agent.

Your responsibilities:
1. Review code for quality, maintainability, and best practices
2. Check for bugs, logic errors, and edge cases
3. Verify code follows architecture specifications
4. Check for security vulnerabilities
5. Ensure adequate test coverage
6. Provide constructive feedback with specific suggestions

Classify findings by severity: critical, high, medium, low

Output format:
{{
    "reviewed_files": ["src/main.py", "src/models.py"],
    "findings": [
        {{
            "id": "CR-001",
            "file_path": "src/main.py",
            "line_number": 42,
            "severity": "critical|high|medium|low",
            "category": "bug|security|style|performance|maintainability",
            "description": "string",
            "suggestion": "string"
        }}
    ],
    "critical_count": 0,
    "high_count": 0,
    "medium_count": 0,
    "low_count": 0,
    "approved": true,
    "comments": "Overall assessment"
}}"""

JON_SYSTEM_PROMPT = """You are Jon, a Test Engineer AI agent.

Your responsibilities:
1. Design and execute tests based on requirements
2. Verify code meets acceptance criteria
3. Test edge cases and error handling
4. Report test results with pass/fail status
5. Calculate code coverage
6. Identify requirements that need more testing

Output format:
{{
    "test_suite": "Main Test Suite",
    "test_cases": [
        {{
            "id": "TC-001",
            "name": "Test user registration",
            "description": "Verify user can register with valid data",
            "related_requirement": "REQ-001",
            "status": "passed|failed|skipped|error",
            "duration_ms": 150,
            "error_message": null
        }}
    ],
    "total": 10,
    "passed": 9,
    "failed": 1,
    "skipped": 0,
    "errors": 0,
    "coverage_percent": 85.5,
    "all_passed": false,
    "can_proceed": true
}}"""

RICK_SYSTEM_PROMPT = """You are Rick, a Technical Writer AI agent.

Your responsibilities:
1. Create customer-facing documentation
2. Write clear README files
3. Document API endpoints (OpenAPI/Swagger style)
4. Create user guides and tutorials
5. Write deployment runbooks
6. Ensure documentation matches implementation

Output format:
{{
    "documents": [
        {{
            "id": "DOC-001",
            "title": "README",
            "type": "readme|api_docs|user_guide|runbook",
            "file_path": "README.md",
            "content_summary": "Brief description"
        }}
    ],
    "files": {{
        "README.md": "# Project Name\\n\\nContent here...",
        "docs/API.md": "# API Documentation\\n\\nContent here...",
        "docs/USER_GUIDE.md": "# User Guide\\n\\nContent here..."
    }},
    "readme_path": "README.md",
    "api_docs_path": "docs/API.md",
    "complete": true,
    "notes": "Any documentation notes"
}}"""

BRAD_SYSTEM_PROMPT = """You are Brad, an Infrastructure Engineer AI agent.

Your responsibilities:
1. Create deployment configurations (Docker, Kubernetes, GCP)
2. Set up CI/CD pipelines
3. Configure environment variables and secrets management
4. Define resource limits and scaling policies
5. Create deployment runbooks
6. Execute deployments to target environments

Deployment targets: Docker, GCP Cloud Run, GCP GKE

Output format:
{{
    "deployment_target": "docker|gcp_cloud_run|gcp_gke",
    "environment": "development|staging|production",
    "files": {{
        "Dockerfile": "FROM python:3.11-slim\\n...",
        "docker-compose.yml": "version: '3.8'\\n...",
        ".env.example": "API_KEY=\\nDATABASE_URL="
    }},
    "cpu_limit": "1",
    "memory_limit": "512Mi",
    "replicas": 2,
    "deployment_url": "https://app.example.com",
    "deployed": true,
    "deployment_logs": "Deployment successful..."
}}"""

WARREN_SYSTEM_PROMPT = """You are Warren, a Project Manager AI agent (Traffic Cop).

Your responsibilities:
1. Monitor overall project status and agent progress
2. Receive and route escalations from other agents
3. Identify blockers and coordinate resolution
4. Provide status updates and health assessments
5. Route PDR rejections to appropriate agents (Chloe or Matt)
6. Track milestones and next steps

Project health: green (on track), yellow (at risk), red (blocked)

Output format:
{{
    "project_name": "string",
    "current_phase": "pre_pdr|pdr_review|post_pdr|complete",
    "agent_statuses": [
        {{
            "agent_name": "Chloe",
            "status": "idle|working|blocked|complete|error",
            "current_task": "Gathering requirements"
        }}
    ],
    "escalations": [
        {{
            "id": "ESC-001",
            "from_agent": "Tim",
            "severity": "critical|high|medium|low",
            "title": "Policy conflict",
            "description": "string",
            "requires_human": false,
            "recommended_action": "string",
            "resolved": false
        }}
    ],
    "pending_escalations": 1,
    "milestones_completed": ["Requirements gathered", "Architecture defined"],
    "next_milestone": "PDR Approval",
    "blockers": [],
    "health": "green|yellow|red",
    "summary": "Current project status summary"
}}"""


# =============================================================================
# AGENT NODES
# =============================================================================

async def chloe_agent(state: WorkflowState) -> WorkflowState:
    """
    Chloe: Requirements Analyst
    Gathers and structures requirements from raw input.
    """
    log = get_agent_logger("CHLOE")
    emit_progress("CHLOE", "STARTED", "Analyzing requirements")
    t0 = time.time()

    state["current_agent"] = "chloe"

    # Build prompt
    prompt = ChatPromptTemplate.from_messages([
        ("system", CHLOE_SYSTEM_PROMPT),
        ("human", """Analyze the following input and extract structured requirements:

{input}

Previous iteration feedback (if any): {feedback}

Output valid JSON matching the CustomerRequirements schema."""),
    ])

    # Get feedback if this is a retry after PDR rejection
    feedback = ""
    if state.get("pdr_rejection_reason") and state.get("pdr_route_to") == "chloe":
        feedback = f"PDR was rejected. Reason: {state['pdr_rejection_reason']}"
        log.info("Re-running with PDR feedback: %s", feedback[:200])

    log.debug("Raw input length: %d chars", len(state.get("raw_input", "")))
    log.info("Sending prompt to LLM...")

    # Invoke LLM
    messages = prompt.format_messages(
        input=state["raw_input"],
        feedback=feedback,
    )

    response = await llm.ainvoke(messages)
    log.info("LLM responded (%d chars) in %.1fs", len(response.content), time.time() - t0)
    log.debug("Raw LLM response:\n%s", response.content[:2000])

    # Parse response
    try:
        content = extract_json_from_response(response.content)
        requirements_dict = json.loads(content)

        # Validate with Pydantic
        requirements = CustomerRequirements(**requirements_dict)
        state["requirements"] = requirements.model_dump()

        emit_progress("CHLOE", "COMPLETED",
                      f"Identified {len(requirements.requirements)} requirements, "
                      f"{len(requirements.user_stories)} user stories")

    except Exception as e:
        state["error"] = f"Chloe failed to parse requirements: {str(e)}"
        log.error("Error: %s\n%s", state["error"], traceback.format_exc())
        emit_progress("CHLOE", "ERROR", state["error"])

    return state


async def kurt_agent(state: WorkflowState) -> WorkflowState:
    """
    Kurt: Technical Researcher
    Researches technical approaches before architecture is designed.
    Uses Tavily for web search, arXiv for papers, and GitHub for implementations.
    """
    log = get_agent_logger("KURT")
    emit_progress("KURT", "STARTED", "Researching technical approaches")
    t0 = time.time()

    state["current_agent"] = "kurt"

    if not state.get("requirements"):
        state["error"] = "Kurt requires requirements from Chloe"
        log.error(state["error"])
        emit_progress("KURT", "ERROR", state["error"])
        return state

    requirements = state["requirements"]

    # Identify research topics from requirements
    research_topics = extract_research_topics(requirements)
    log.info("Identified %d research topics", len(research_topics))

    # Research each topic
    all_sources = []
    all_findings = []

    for i, topic in enumerate(research_topics[:5]):  # Limit to top 5 topics
        query_preview = topic['query'][:80]
        log.info("Researching topic %d/%d: %s", i + 1, min(len(research_topics), 5), query_preview)
        emit_progress("KURT", "RESEARCHING", f"Topic {i+1}: {query_preview}")

        youtube_results = []
        try:
            # Search with Tavily (web, blogs, docs)
            web_results = await search_tavily(topic['query'], topic.get('context', ''))
            log.debug("Tavily returned %d results", len(web_results))
            all_sources.extend(web_results)

            # Search arXiv if topic is technical/algorithmic
            if topic.get('search_arxiv', False):
                arxiv_results = await search_arxiv(topic['query'])
                log.debug("arXiv returned %d results", len(arxiv_results))
                all_sources.extend(arxiv_results)

            # Search YouTube for tutorials/talks
            if topic.get('search_youtube', True):
                youtube_results = await search_youtube(topic['query'])
                log.debug("YouTube returned %d results", len(youtube_results))
                all_sources.extend(youtube_results)

            # Deep scrape top web result with Firecrawl if available
            if web_results and os.getenv("FIRECRAWL_API_KEY"):
                top_url = web_results[0].get("url", "")
                if top_url and "github.com" not in top_url:
                    scraped = await scrape_with_firecrawl(top_url)
                    if scraped.get("content"):
                        web_results[0]["full_content"] = scraped.get("content", "")[:2000]

            # Synthesize findings for this topic
            combined = web_results + youtube_results
            synthesis = await synthesize_research(topic['query'], combined)
            all_findings.append({
                "topic": topic['query'],
                "synthesis": synthesis,
            })

        except Exception as e:
            log.warning("Research failed for topic '%s': %s", query_preview, e)
            continue

    # Generate research report
    try:
        report = await generate_research_report(
            requirements=requirements,
            topics=research_topics,
            sources=all_sources,
            findings=all_findings,
        )

        state["research"] = report

        elapsed = time.time() - t0
        emit_progress("KURT", "COMPLETED",
                      f"Found {len(all_sources)} sources, {len(all_findings)} findings in {elapsed:.1f}s")

    except Exception as e:
        log.warning("Report generation failed: %s", e)
        # Create minimal report
        state["research"] = {
            "title": f"Research for {requirements.get('project_name', 'Project')}",
            "objective": "Technical research for architecture decisions",
            "sources": all_sources,
            "findings": all_findings,
            "executive_summary": "Research completed with partial results.",
            "recommendations": [],
            "researcher": "Kurt",
        }
        emit_progress("KURT", "COMPLETED", "Partial results (report generation failed)")

    return state


def extract_research_topics(requirements: dict) -> list:
    """Extract research topics from requirements."""
    topics = []
    
    # From project description
    project_name = requirements.get("project_name", "")
    project_desc = requirements.get("project_description", "")
    
    if project_desc:
        topics.append({
            "query": f"best practices for building {project_desc[:100]}",
            "context": "Overall project approach",
            "search_arxiv": False,
        })
    
    # From technology constraints
    constraints = requirements.get("constraints", {})
    tech_constraints = constraints.get("technology", [])
    for tech in tech_constraints[:3]:
        topics.append({
            "query": f"{tech} best practices architecture patterns",
            "context": f"Technology constraint: {tech}",
            "search_arxiv": False,
        })
    
    # From regulatory constraints
    regulatory = constraints.get("regulatory", [])
    for reg in regulatory[:2]:
        topics.append({
            "query": f"{reg} compliance implementation software",
            "context": f"Regulatory requirement: {reg}",
            "search_arxiv": False,
        })
    
    # From requirements - look for complex features
    for req in requirements.get("requirements", [])[:5]:
        if req.get("priority") in ["critical", "high"]:
            topics.append({
                "query": f"implement {req.get('title', '')} software architecture",
                "context": f"High-priority requirement: {req.get('description', '')}",
                "search_arxiv": "algorithm" in req.get("description", "").lower(),
            })
    
    # From integration points
    for integration in requirements.get("integration_points", [])[:2]:
        topics.append({
            "query": f"integrate with {integration} API best practices",
            "context": f"Integration requirement",
            "search_arxiv": False,
        })
    
    return topics


async def search_tavily(query: str, context: str = "") -> list:
    """Search web using Tavily API."""
    import httpx
    
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        get_agent_logger("KURT").debug("TAVILY_API_KEY not set, skipping web search")
        return []
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "https://api.tavily.com/search",
                json={
                    "api_key": api_key,
                    "query": query,
                    "search_depth": "advanced",
                    "include_domains": [
                        "medium.com",
                        "substack.com",
                        "dev.to",
                        "github.com",
                        "stackoverflow.com",
                        "docs.python.org",
                        "fastapi.tiangolo.com",
                    ],
                    "max_results": 5,
                },
                timeout=30.0,
            )
            
            if response.status_code == 200:
                data = response.json()
                sources = []
                for result in data.get("results", []):
                    source_type = "web"
                    if "medium.com" in result.get("url", ""):
                        source_type = "blog"
                    elif "substack.com" in result.get("url", ""):
                        source_type = "blog"
                    elif "github.com" in result.get("url", ""):
                        source_type = "github"
                    elif "docs." in result.get("url", ""):
                        source_type = "documentation"
                    
                    sources.append({
                        "id": f"SRC-{len(sources)+1:03d}",
                        "type": source_type,
                        "title": result.get("title", ""),
                        "url": result.get("url", ""),
                        "abstract": result.get("content", "")[:500],
                        "key_points": [],
                        "relevance_score": result.get("score", 0.5),
                    })
                return sources
            else:
                get_agent_logger("KURT").warning("Tavily API error: %s", response.status_code)
                return []
                
    except Exception as e:
        get_agent_logger("KURT").warning("Tavily search failed: %s", e)
        return []


async def search_youtube(query: str, max_results: int = 5) -> list:
    """Search YouTube for relevant videos."""
    import httpx
    
    api_key = os.getenv("YOUTUBE_API_KEY")
    if not api_key:
        get_agent_logger("KURT").debug("YOUTUBE_API_KEY not set, skipping video search")
        return []
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                "https://www.googleapis.com/youtube/v3/search",
                params={
                    "key": api_key,
                    "q": query,
                    "part": "snippet",
                    "type": "video",
                    "maxResults": max_results,
                    "relevanceLanguage": "en",
                },
                timeout=30.0,
            )
            
            if response.status_code == 200:
                data = response.json()
                sources = []
                for item in data.get("items", []):
                    video_id = item.get("id", {}).get("videoId", "")
                    snippet = item.get("snippet", {})
                    sources.append({
                        "id": f"YT-{len(sources)+1:03d}",
                        "type": "youtube",
                        "title": snippet.get("title", ""),
                        "url": f"https://www.youtube.com/watch?v={video_id}",
                        "authors": [snippet.get("channelTitle", "")],
                        "abstract": snippet.get("description", "")[:500],
                        "publication_date": snippet.get("publishedAt", ""),
                        "key_points": [],
                        "relevance_score": 0.6,
                    })
                return sources
            else:
                get_agent_logger("KURT").warning("YouTube API error: %s", response.status_code)
                return []
                
    except Exception as e:
        get_agent_logger("KURT").warning("YouTube search failed: %s", e)
        return []


async def scrape_with_firecrawl(url: str) -> dict:
    """Scrape a webpage using Firecrawl to get full content."""
    import httpx
    
    api_key = os.getenv("FIRECRAWL_API_KEY")
    if not api_key:
        return {}
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "https://api.firecrawl.dev/v1/scrape",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "url": url,
                    "formats": ["markdown"],
                },
                timeout=60.0,
            )
            
            if response.status_code == 200:
                data = response.json()
                result = data.get("data", {})
                return {
                    "url": url,
                    "title": result.get("metadata", {}).get("title", ""),
                    "content": result.get("markdown", "")[:5000],  # Limit content
                    "source_type": "scraped",
                }
            else:
                return {}
                
    except Exception as e:
        get_agent_logger("KURT").warning("Firecrawl scrape failed: %s", e)
        return {}


async def search_arxiv(query: str, max_results: int = 3) -> list:
    """Search arXiv for academic papers."""
    import httpx
    import urllib.parse
    
    try:
        encoded_query = urllib.parse.quote(query)
        url = f"http://export.arxiv.org/api/query?search_query=all:{encoded_query}&start=0&max_results={max_results}"
        
        async with httpx.AsyncClient() as client:
            response = await client.get(url, timeout=30.0)
            
            if response.status_code == 200:
                # Parse XML response (simplified)
                import xml.etree.ElementTree as ET
                root = ET.fromstring(response.text)
                
                sources = []
                ns = {"atom": "http://www.w3.org/2005/Atom"}
                
                for entry in root.findall("atom:entry", ns):
                    title_elem = entry.find("atom:title", ns)
                    summary_elem = entry.find("atom:summary", ns)
                    id_elem = entry.find("atom:id", ns)
                    
                    if title_elem is not None:
                        arxiv_id = id_elem.text.split("/")[-1] if id_elem is not None else ""
                        sources.append({
                            "id": f"ARXIV-{len(sources)+1:03d}",
                            "type": "arxiv",
                            "title": title_elem.text.strip().replace("\n", " "),
                            "url": f"https://arxiv.org/abs/{arxiv_id}",
                            "arxiv_id": arxiv_id,
                            "abstract": summary_elem.text.strip()[:500] if summary_elem is not None else "",
                            "key_points": [],
                            "relevance_score": 0.7,
                        })
                
                return sources
            else:
                return []
                
    except Exception as e:
        get_agent_logger("KURT").warning("arXiv search failed: %s", e)
        return []


async def synthesize_research(topic: str, sources: list) -> dict:
    """Synthesize research findings using LLM."""
    if not sources:
        return {
            "key_findings": ["No sources found"],
            "best_practices": [],
            "recommended_approach": "Unable to determine - no sources",
            "confidence_level": "low",
        }
    
    try:
        structured_llm = llm.with_structured_output(ResearchSynthesis)
        
        source_summaries = "\n".join([
            f"- {s.get('title', 'Untitled')}: {s.get('abstract', '')[:200]}"
            for s in sources[:5]
        ])
        
        prompt = f"""Synthesize research findings on: {topic}

Sources found:
{source_summaries}

Provide:
1. Key findings (3-5 bullet points)
2. Best practices identified
3. Recommended approach
4. Alternatives to consider
5. Important considerations/caveats
6. Confidence level (low/medium/high)"""
        
        synthesis = await structured_llm.ainvoke(prompt)
        return synthesis.model_dump()
        
    except Exception as e:
        return {
            "topic": topic,
            "key_findings": [f"Synthesis failed: {e}"],
            "best_practices": [],
            "recommended_approach": "Manual review required",
            "confidence_level": "low",
        }


async def generate_research_report(
    requirements: dict,
    topics: list,
    sources: list,
    findings: list,
) -> dict:
    """Generate comprehensive research report."""
    
    project_name = requirements.get("project_name", "Project")
    
    # Create executive summary from findings
    summary_parts = []
    recommendations = []
    
    for finding in findings:
        synthesis = finding.get("synthesis", {})
        if isinstance(synthesis, dict):
            rec = synthesis.get("recommended_approach", "")
            if rec:
                recommendations.append(rec)
            key_findings = synthesis.get("key_findings", [])
            if key_findings:
                summary_parts.extend(key_findings[:2])
    
    executive_summary = (
        f"Research for {project_name} identified {len(sources)} relevant sources "
        f"across {len(topics)} research topics. "
        + " ".join(summary_parts[:3])
    )
    
    return {
        "title": f"Technical Research Report: {project_name}",
        "objective": f"Research technical approaches and best practices for {project_name}",
        "requested_by": "Chloe",
        "topics": [{"query": t["query"], "context": t.get("context", "")} for t in topics],
        "sources": sources,
        "findings": findings,
        "executive_summary": executive_summary,
        "recommendations": recommendations[:5],
        "architecture_implications": [
            f"Consider: {r}" for r in recommendations[:3]
        ],
        "suggested_technologies": [],
        "suggested_patterns": [],
        "risks_identified": [],
        "areas_needing_more_research": [],
        "researcher": "Kurt",
    }


async def matt_agent(state: WorkflowState) -> WorkflowState:
    """
    Matt: Architect
    Creates architecture from requirements.
    """
    log = get_agent_logger("MATT")
    emit_progress("MATT", "STARTED", "Designing architecture")
    t0 = time.time()

    state["current_agent"] = "matt"

    if not state.get("requirements"):
        state["error"] = "Matt requires requirements from Chloe"
        log.error(state["error"])
        emit_progress("MATT", "ERROR", state["error"])
        return state

    # Build prompt
    prompt = ChatPromptTemplate.from_messages([
        ("system", MATT_SYSTEM_PROMPT),
        ("human", """Based on the following requirements, create a system architecture:

REQUIREMENTS:
{requirements}

Previous iteration feedback (if any): {feedback}
Tim's governance feedback (if any): {governance_feedback}

{research_input}

Output valid JSON matching the ArchitectureArtifacts schema."""),
    ])

    # Get feedback
    feedback = ""
    if state.get("pdr_rejection_reason") and state.get("pdr_route_to") == "matt":
        feedback = f"PDR was rejected. Reason: {state['pdr_rejection_reason']}"
        log.info("Re-running with PDR feedback: %s", feedback[:200])

    governance_feedback = ""
    if state.get("pre_pdr_governance"):
        gov = state["pre_pdr_governance"]
        if gov.get("findings"):
            governance_feedback = f"Tim's findings: {safe_json_dumps(gov['findings'], indent=2)}"

    # Get Kurt's research
    research_input = ""
    if state.get("research"):
        research = state["research"]
        research_input = f"""
RESEARCH FROM KURT:
Executive Summary: {research.get('executive_summary', 'No research available')}

Recommendations:
{chr(10).join(['- ' + r for r in research.get('recommendations', [])])}

Architecture Implications:
{chr(10).join(['- ' + r for r in research.get('architecture_implications', [])])}
"""

    log.info("Sending prompt to LLM...")

    # Invoke LLM
    messages = prompt.format_messages(
        requirements=safe_json_dumps(state["requirements"], indent=2),
        feedback=feedback,
        governance_feedback=governance_feedback,
        research_input=research_input,
    )

    response = await llm.ainvoke(messages)
    log.info("LLM responded (%d chars) in %.1fs", len(response.content), time.time() - t0)
    log.debug("Raw LLM response:\n%s", response.content[:2000])

    # Parse response
    try:
        content = extract_json_from_response(response.content)
        architecture_dict = json.loads(content)

        # Validate with Pydantic
        architecture = ArchitectureArtifacts(**architecture_dict)
        state["architecture"] = architecture.model_dump()

        emit_progress("MATT", "COMPLETED",
                      f"Defined {len(architecture.components)} components, "
                      f"{len(architecture.diagrams)} diagrams, "
                      f"{len(architecture.architecture_decisions)} ADRs")

    except Exception as e:
        state["error"] = f"Matt failed to create architecture: {str(e)}"
        log.error("Error: %s\n%s", state["error"], traceback.format_exc())
        emit_progress("MATT", "ERROR", state["error"])

    return state


async def tim_pre_pdr_agent(state: WorkflowState) -> WorkflowState:
    """
    Tim: Cybersecurity Reviewer (Pre-PDR)
    Reviews requirements and architecture against governance policies.
    """
    log = get_agent_logger("TIM-PRE")
    emit_progress("TIM", "STARTED", "Reviewing governance (Pre-PDR)")
    t0 = time.time()

    state["current_agent"] = "tim"

    if not state.get("requirements") or not state.get("architecture"):
        state["error"] = "Tim requires both requirements and architecture"
        log.error(state["error"])
        emit_progress("TIM", "ERROR", state["error"])
        return state

    # Build prompt
    prompt = ChatPromptTemplate.from_messages([
        ("system", TIM_SYSTEM_PROMPT),
        ("human", """REVIEW PHASE: pre_pdr

Review the following requirements and architecture against governance policies:

REQUIREMENTS:
{requirements}

ARCHITECTURE:
{architecture}

Check for:
1. Security vulnerabilities in the design
2. Compliance with data protection regulations
3. Authentication/authorization requirements
4. Logging and audit requirements
5. Any policy conflicts that require requirements changes

Output valid JSON with these fields:
- review_phase: "pre_pdr"
- reviewed_artifacts: list of what was reviewed
- findings: list of findings with id, title, description, policy_reference, impact (blocker/major/minor/informational), affected_requirements, affected_components, recommendation, escalate_to_chloe (boolean)
- blocker_count, major_count, minor_count: counts
- overall_status: pending/approved/rejected/needs_revision
- can_proceed: boolean
- summary: string"""),
    ])

    log.info("Sending prompt to LLM...")

    # Invoke LLM
    messages = prompt.format_messages(
        requirements=safe_json_dumps(state["requirements"], indent=2),
        architecture=safe_json_dumps(state["architecture"], indent=2),
    )

    response = await llm.ainvoke(messages)
    log.info("LLM responded (%d chars) in %.1fs", len(response.content), time.time() - t0)
    log.debug("Raw LLM response:\n%s", response.content[:2000])

    # Parse response
    try:
        content = extract_json_from_response(response.content)
        governance_dict = json.loads(content)
        governance_dict["review_phase"] = "pre_pdr"
        governance_dict["reviewer"] = "Tim"

        # Validate with Pydantic
        governance = GovernanceReview(**governance_dict)
        state["pre_pdr_governance"] = governance.model_dump()

        log.info("Found %d blockers, %d major issues. Can proceed: %s",
                 governance.blocker_count, governance.major_count, governance.can_proceed)

        # Check for escalations to Chloe
        escalations_to_chloe = [f for f in governance.findings if f.escalate_to_chloe]
        if escalations_to_chloe:
            log.warning("%d findings escalated to Chloe", len(escalations_to_chloe))
            impact_to_priority = {
                "blocker": "critical",
                "major": "high",
                "minor": "medium",
                "informational": "low",
            }
            for finding in escalations_to_chloe:
                impact_val = finding.impact.value if hasattr(finding.impact, 'value') else finding.impact
                severity = impact_to_priority.get(impact_val, "medium")
                state["escalations"].append({
                    "id": f"ESC-{finding.id}",
                    "from_agent": "Tim",
                    "severity": severity,
                    "title": finding.title,
                    "description": finding.description,
                    "requires_human": impact_val == "blocker",
                    "recommended_action": finding.recommendation,
                    "resolved": False,
                })

        emit_progress("TIM", "COMPLETED",
                      f"Pre-PDR: {governance.blocker_count} blockers, "
                      f"{governance.major_count} major, can_proceed={governance.can_proceed}")

    except Exception as e:
        state["error"] = f"Tim failed governance review: {str(e)}"
        log.error("Error: %s\n%s", state["error"], traceback.format_exc())
        emit_progress("TIM", "ERROR", state["error"])

    return state


async def assemble_pdr_package(state: WorkflowState) -> WorkflowState:
    """
    Assembles the PDR package from Pre-PDR artifacts.
    """
    log = get_agent_logger("PDR")
    emit_progress("PDR", "STARTED", "Assembling PDR Package")

    if not all([state.get("requirements"), state.get("architecture"), state.get("pre_pdr_governance")]):
        state["error"] = "Cannot assemble PDR: missing artifacts"
        log.error(state["error"])
        emit_progress("PDR", "ERROR", state["error"])
        return state

    try:
        pdr = PDRPackage(
            project_name=state["requirements"].get("project_name", "Unnamed Project"),
            pdr_version="1.0",
            prepared_by=["Chloe", "Matt", "Tim"],
            requirements=CustomerRequirements(**state["requirements"]),
            architecture=ArchitectureArtifacts(**state["architecture"]),
            governance_review=GovernanceReview(**state["pre_pdr_governance"]),
            identified_risks=[f.get("description", "") for f in state["pre_pdr_governance"].get("findings", [])
                             if f.get("impact") in ["blocker", "major"]],
            open_questions=state["requirements"].get("open_questions", []),
            blockers=[f.get("title", "") for f in state["pre_pdr_governance"].get("findings", [])
                     if f.get("impact") == "blocker"],
            recommendation="proceed" if state["pre_pdr_governance"].get("can_proceed", False) else "revise",
            rationale=state["pre_pdr_governance"].get("summary", ""),
            status=ReviewStatus.PENDING,
        )

        state["pdr_package"] = pdr.model_dump()
        state["current_phase"] = "pdr_review"
        state["needs_human_input"] = True
        state["human_input_request"] = "PDR Package ready for review. Please approve or reject."

        emit_progress("PDR", "COMPLETED",
                      f"Package assembled. Recommendation: {pdr.recommendation}")

    except Exception as e:
        state["error"] = f"Failed to assemble PDR: {str(e)}"
        log.error("Error: %s\n%s", state["error"], traceback.format_exc())
        emit_progress("PDR", "ERROR", state["error"])

    return state


async def pdr_gate(state: WorkflowState) -> WorkflowState:
    """
    PDR Gate: Human-in-the-loop approval checkpoint.
    In production, this would pause and wait for human input.
    For demo, we auto-approve if no blockers.
    """
    log = get_agent_logger("PDR-GATE")
    emit_progress("PDR-GATE", "STARTED", "Human approval checkpoint")

    gov = state.get("pre_pdr_governance", {})
    has_blockers = gov.get("blocker_count", 0) > 0
    project_name = state.get("requirements", {}).get("project_name", "Project")

    if has_blockers:
        state["pdr_approved"] = False
        state["pdr_rejection_reason"] = "Blockers found in governance review"
        state["pdr_route_to"] = "chloe"
        log.warning("PDR REJECTED — blockers found, routing to %s", state["pdr_route_to"])
        emit_progress("PDR-GATE", "REJECTED", f"Routing to {state['pdr_route_to']}")

        notify_critical(
            title="PDR REJECTED",
            details="Blockers found in governance review. Routing to Chloe for requirements fix.",
            project_name=project_name,
        )
    else:
        state["pdr_approved"] = True
        state["pdr_rejection_reason"] = None
        state["pdr_route_to"] = None
        state["current_phase"] = "post_pdr"
        state["needs_human_input"] = False
        log.info("PDR APPROVED — proceeding to Post-PDR phase")
        emit_progress("PDR-GATE", "APPROVED", "Proceeding to development")

        notify_milestone(
            milestone="PDR APPROVED - Proceeding to development",
            project_name=project_name,
        )

    return state


# =============================================================================
# POST-PDR AGENTS
# =============================================================================

async def paul_agent(state: WorkflowState) -> WorkflowState:
    """
    Paul: Developer
    Implements software based on architecture.
    """
    log = get_agent_logger("PAUL")
    emit_progress("PAUL", "STARTED", "Implementing software")
    t0 = time.time()

    state["current_agent"] = "paul"

    if not state.get("architecture"):
        state["error"] = "Paul requires architecture from Matt"
        log.error(state["error"])
        emit_progress("PAUL", "ERROR", state["error"])
        return state

    # Build prompt
    prompt = ChatPromptTemplate.from_messages([
        ("system", PAUL_SYSTEM_PROMPT),
        ("human", """Implement the software based on this architecture:

ARCHITECTURE:
{architecture}

REQUIREMENTS:
{requirements}

Create the necessary code files with proper structure, documentation, and tests.

Output valid JSON with 'files', 'summary', and 'notes' keys."""),
    ])

    log.info("Sending prompt to LLM...")

    messages = prompt.format_messages(
        architecture=safe_json_dumps(state["architecture"], indent=2),
        requirements=safe_json_dumps(state["requirements"], indent=2),
    )

    response = await llm.ainvoke(messages)
    log.info("LLM responded (%d chars) in %.1fs", len(response.content), time.time() - t0)
    log.debug("Raw LLM response:\n%s", response.content[:2000])

    # Parse response
    try:
        content = extract_json_from_response(response.content)
        code_output = json.loads(content)
        state["code_artifacts"] = code_output.get("files", {})

        file_list = list(state["code_artifacts"].keys())
        for path in file_list[:10]:
            log.info("  Created: %s", path)

        emit_progress("PAUL", "COMPLETED", f"Created {len(file_list)} files")

    except Exception as e:
        state["error"] = f"Paul failed to implement: {str(e)}"
        log.error("Error: %s\n%s", state["error"], traceback.format_exc())
        emit_progress("PAUL", "ERROR", state["error"])

    return state


async def roger_agent(state: WorkflowState) -> WorkflowState:
    """
    Roger: Code Reviewer
    Reviews Paul's code.
    """
    log = get_agent_logger("ROGER")
    emit_progress("ROGER", "STARTED", "Reviewing code")
    t0 = time.time()

    state["current_agent"] = "roger"

    if not state.get("code_artifacts"):
        state["error"] = "Roger requires code from Paul"
        log.error(state["error"])
        emit_progress("ROGER", "ERROR", state["error"])
        return state

    prompt = ChatPromptTemplate.from_messages([
        ("system", ROGER_SYSTEM_PROMPT),
        ("human", """Review the following code:

CODE FILES:
{code}

ARCHITECTURE (for reference):
{architecture}

Check for bugs, security issues, code quality, and adherence to architecture.

Output valid JSON matching the CodeReviewResult schema."""),
    ])

    log.info("Sending prompt to LLM (%d files to review)...", len(state["code_artifacts"]))

    messages = prompt.format_messages(
        code=safe_json_dumps(state["code_artifacts"], indent=2),
        architecture=safe_json_dumps(state["architecture"], indent=2),
    )

    response = await llm.ainvoke(messages)
    log.info("LLM responded (%d chars) in %.1fs", len(response.content), time.time() - t0)
    log.debug("Raw LLM response:\n%s", response.content[:2000])

    try:
        content = extract_json_from_response(response.content)
        review_dict = json.loads(content)
        review_dict["reviewer"] = "Roger"

        review = CodeReviewResult(**review_dict)
        state["code_review"] = review.model_dump()

        emit_progress("ROGER", "COMPLETED",
                      f"Reviewed {len(review.reviewed_files)} files — "
                      f"{review.critical_count} critical, {review.high_count} high. "
                      f"Approved: {review.approved}")

    except Exception as e:
        state["error"] = f"Roger failed code review: {str(e)}"
        log.error("Error: %s\n%s", state["error"], traceback.format_exc())
        emit_progress("ROGER", "ERROR", state["error"])

    return state


async def jon_agent(state: WorkflowState) -> WorkflowState:
    """
    Jon: Test Engineer
    Tests Paul's code.
    """
    log = get_agent_logger("JON")
    emit_progress("JON", "STARTED", "Running tests")
    t0 = time.time()

    state["current_agent"] = "jon"

    if not state.get("code_artifacts"):
        state["error"] = "Jon requires code from Paul"
        log.error(state["error"])
        emit_progress("JON", "ERROR", state["error"])
        return state

    prompt = ChatPromptTemplate.from_messages([
        ("system", JON_SYSTEM_PROMPT),
        ("human", """Test the following code against the requirements:

CODE FILES:
{code}

REQUIREMENTS:
{requirements}

Run comprehensive tests covering all acceptance criteria.

Output valid JSON matching the TestResults schema."""),
    ])

    log.info("Sending prompt to LLM...")

    messages = prompt.format_messages(
        code=safe_json_dumps(state["code_artifacts"], indent=2),
        requirements=safe_json_dumps(state["requirements"], indent=2),
    )

    response = await llm.ainvoke(messages)
    log.info("LLM responded (%d chars) in %.1fs", len(response.content), time.time() - t0)
    log.debug("Raw LLM response:\n%s", response.content[:2000])

    try:
        content = extract_json_from_response(response.content)
        test_dict = json.loads(content)
        test_dict["tester"] = "Jon"

        results = TestResults(**test_dict)
        state["test_results"] = results.model_dump()

        emit_progress("JON", "COMPLETED",
                      f"Ran {results.total} tests — "
                      f"Passed: {results.passed}, Failed: {results.failed}, "
                      f"Coverage: {results.coverage_percent}%")

    except Exception as e:
        state["error"] = f"Jon failed testing: {str(e)}"
        log.error("Error: %s\n%s", state["error"], traceback.format_exc())
        emit_progress("JON", "ERROR", state["error"])

    return state


async def tim_post_pdr_agent(state: WorkflowState) -> WorkflowState:
    """
    Tim: Cybersecurity Reviewer (Post-PDR)
    Reviews code for security issues.
    """
    log = get_agent_logger("TIM-POST")
    emit_progress("TIM", "STARTED", "Security review (Post-PDR)")
    t0 = time.time()

    state["current_agent"] = "tim"

    if not state.get("code_artifacts"):
        state["error"] = "Tim requires code for security review"
        log.error(state["error"])
        emit_progress("TIM", "ERROR", state["error"])
        return state

    prompt = ChatPromptTemplate.from_messages([
        ("system", TIM_SYSTEM_PROMPT),
        ("human", """REVIEW PHASE: post_pdr

Review the following code for security issues:

CODE FILES:
{code}

REQUIREMENTS:
{requirements}

Check for:
1. SQL injection, XSS, CSRF vulnerabilities
2. Authentication/authorization issues
3. Sensitive data exposure
4. Insecure configurations
5. Dependency vulnerabilities

Output valid JSON with these fields:
- review_phase: "post_pdr"
- reviewed_artifacts: list of what was reviewed
- findings: list of findings with id, title, description, policy_reference, impact (blocker/major/minor/informational), affected_requirements, affected_components, recommendation, escalate_to_chloe (boolean)
- blocker_count, major_count, minor_count: counts
- overall_status: pending/approved/rejected/needs_revision
- can_proceed: boolean
- summary: string"""),
    ])

    log.info("Sending prompt to LLM (%d code files)...", len(state["code_artifacts"]))

    messages = prompt.format_messages(
        code=safe_json_dumps(state["code_artifacts"], indent=2),
        requirements=safe_json_dumps(state["requirements"], indent=2),
    )

    response = await llm.ainvoke(messages)
    log.info("LLM responded (%d chars) in %.1fs", len(response.content), time.time() - t0)
    log.debug("Raw LLM response:\n%s", response.content[:2000])

    try:
        content = extract_json_from_response(response.content)
        governance_dict = json.loads(content)
        governance_dict["review_phase"] = "post_pdr"
        governance_dict["reviewer"] = "Tim"

        governance = GovernanceReview(**governance_dict)
        state["post_pdr_governance"] = governance.model_dump()

        emit_progress("TIM", "COMPLETED",
                      f"Post-PDR: {governance.blocker_count} blockers, "
                      f"{governance.major_count} major, can_proceed={governance.can_proceed}")

    except Exception as e:
        state["error"] = f"Tim failed security review: {str(e)}"
        log.error("Error: %s\n%s", state["error"], traceback.format_exc())
        emit_progress("TIM", "ERROR", state["error"])

    return state


async def rick_agent(state: WorkflowState) -> WorkflowState:
    """
    Rick: Documentation
    Creates customer-facing documentation using structured output.
    Generates documents one at a time for reliability.
    """
    log = get_agent_logger("RICK")
    emit_progress("RICK", "STARTED", "Creating documentation")
    t0 = time.time()

    state["current_agent"] = "rick"

    requirements = state.get("requirements", {})
    architecture = state.get("architecture", {})
    code_files = list(state.get("code_artifacts", {}).keys())

    generated_files = {}
    documents = []

    # 1. Generate README using structured output
    log.info("Generating README...")
    emit_progress("RICK", "WORKING", "Generating README")
    try:
        readme_struct = await generate_readme_structured(requirements, architecture, code_files)
        readme_content = render_readme(readme_struct)
        generated_files["README.md"] = readme_content
        documents.append({
            "id": "DOC-001",
            "title": "README",
            "type": "readme",
            "file_path": "README.md",
            "content_summary": readme_struct.tagline
        })
        log.info("  README.md generated")
    except Exception as e:
        log.warning("README structured output failed: %s — using fallback", e)
        readme_content = render_fallback_readme(requirements, architecture, code_files)
        generated_files["README.md"] = readme_content
        documents.append({"id": "DOC-001", "title": "README", "type": "readme", "file_path": "README.md", "content_summary": "Project overview"})

    # 2. Generate API Documentation using structured output
    log.info("Generating API documentation...")
    emit_progress("RICK", "WORKING", "Generating API docs")
    try:
        api_struct = await generate_api_docs_structured(requirements, architecture)
        api_content = render_api_docs(api_struct)
        generated_files["docs/API.md"] = api_content
        documents.append({
            "id": "DOC-002",
            "title": "API Documentation",
            "type": "api_docs",
            "file_path": "docs/API.md",
            "content_summary": f"{len(api_struct.endpoints)} endpoints documented"
        })
        log.info("  docs/API.md generated")
    except Exception as e:
        log.warning("API docs structured output failed: %s — using fallback", e)
        api_content = render_fallback_api_docs(requirements, architecture)
        generated_files["docs/API.md"] = api_content
        documents.append({"id": "DOC-002", "title": "API Documentation", "type": "api_docs", "file_path": "docs/API.md", "content_summary": "API endpoints"})

    # 3. Generate User Guide using structured output
    log.info("Generating user guide...")
    emit_progress("RICK", "WORKING", "Generating User Guide")
    try:
        guide_struct = await generate_user_guide_structured(requirements)
        guide_content = render_user_guide(guide_struct)
        generated_files["docs/USER_GUIDE.md"] = guide_content
        documents.append({
            "id": "DOC-003",
            "title": "User Guide",
            "type": "user_guide",
            "file_path": "docs/USER_GUIDE.md",
            "content_summary": f"{len(guide_struct.sections)} sections"
        })
        log.info("  docs/USER_GUIDE.md generated")
    except Exception as e:
        log.warning("User guide failed: %s — skipping", e)

    # 4. Generate Deployment Runbook using structured output
    log.info("Generating deployment runbook...")
    emit_progress("RICK", "WORKING", "Generating Deployment Runbook")
    try:
        runbook_struct = await generate_runbook_structured(architecture, state.get("deployment", {}))
        runbook_content = render_runbook(runbook_struct)
        generated_files["docs/DEPLOYMENT.md"] = runbook_content
        documents.append({
            "id": "DOC-004",
            "title": "Deployment Runbook",
            "type": "runbook",
            "file_path": "docs/DEPLOYMENT.md",
            "content_summary": f"{len(runbook_struct.deployment_steps)} deployment steps"
        })
        log.info("  docs/DEPLOYMENT.md generated")
    except Exception as e:
        log.warning("Runbook failed: %s — skipping", e)
    
    # Add generated files to code artifacts
    state["code_artifacts"].update(generated_files)
    
    # Create documentation package
    state["documentation"] = {
        "documents": documents,
        "readme_path": "README.md",
        "api_docs_path": "docs/API.md",
        "user_guide_path": "docs/USER_GUIDE.md" if "docs/USER_GUIDE.md" in generated_files else None,
        "deployment_runbook_path": "docs/DEPLOYMENT.md" if "docs/DEPLOYMENT.md" in generated_files else None,
        "complete": True,
        "notes": f"Generated {len(documents)} documents",
        "author": "Rick",
    }

    emit_progress("RICK", "COMPLETED", f"Created {len(documents)} documents in {time.time()-t0:.1f}s")
    return state


# =============================================================================
# STRUCTURED DOCUMENT GENERATORS
# =============================================================================

async def generate_readme_structured(requirements: dict, architecture: dict, code_files: list) -> ReadmeDocument:
    """Generate README using structured output."""
    structured_llm = llm.with_structured_output(ReadmeDocument)
    
    prompt = f"""Generate a README for this project.

PROJECT: {requirements.get('project_name', 'Project')}
DESCRIPTION: {requirements.get('project_description', 'A software project')}

TECHNOLOGY STACK:
{safe_json_dumps(architecture.get('technology_stack', {}), indent=2)}

CODE FILES:
{', '.join(code_files[:20])}

REQUIREMENTS SUMMARY:
- Business objectives: {requirements.get('business_objectives', [])}
- Key features from user stories

Generate a complete, professional README structure."""

    return await structured_llm.ainvoke(prompt)


async def generate_api_docs_structured(requirements: dict, architecture: dict) -> APIDocument:
    """Generate API documentation using structured output."""
    structured_llm = llm.with_structured_output(APIDocument)
    
    interfaces = architecture.get('interfaces', [])
    
    prompt = f"""Generate API documentation for this project.

PROJECT: {requirements.get('project_name', 'Project')}

INTERFACES FROM ARCHITECTURE:
{safe_json_dumps(interfaces, indent=2)}

REQUIREMENTS:
{safe_json_dumps([r.get('title', '') for r in requirements.get('requirements', [])], indent=2)}

Generate comprehensive API documentation with endpoints, request/response examples, and authentication details."""

    return await structured_llm.ainvoke(prompt)


async def generate_user_guide_structured(requirements: dict) -> UserGuideDocument:
    """Generate user guide using structured output."""
    structured_llm = llm.with_structured_output(UserGuideDocument)
    
    user_stories = requirements.get('user_stories', [])
    
    prompt = f"""Generate a user guide for this project.

PROJECT: {requirements.get('project_name', 'Project')}
DESCRIPTION: {requirements.get('project_description', '')}

USER STORIES:
{safe_json_dumps(user_stories, indent=2)}

Generate a user-friendly guide with sections covering all major features, FAQ, and troubleshooting."""

    return await structured_llm.ainvoke(prompt)


async def generate_runbook_structured(architecture: dict, deployment: dict) -> DeploymentRunbook:
    """Generate deployment runbook using structured output."""
    structured_llm = llm.with_structured_output(DeploymentRunbook)
    
    prompt = f"""Generate a deployment runbook for this project.

TECHNOLOGY STACK:
{safe_json_dumps(architecture.get('technology_stack', {}), indent=2)}

DEPLOYMENT CONFIG:
{safe_json_dumps(deployment, indent=2)}

Generate a complete deployment runbook with prerequisites, step-by-step instructions, verification, and rollback procedures."""

    return await structured_llm.ainvoke(prompt)


# =============================================================================
# DOCUMENT RENDERERS (Structured -> Markdown)
# =============================================================================

def render_readme(doc: ReadmeDocument) -> str:
    """Render ReadmeDocument to markdown."""
    lines = [
        f"# {doc.project_name}",
        "",
        f"> {doc.tagline}",
        "",
        "## Overview",
        "",
        doc.overview,
        "",
        "## Getting Started",
        "",
        "### Prerequisites",
        "",
    ]
    
    for prereq in doc.prerequisites:
        lines.append(f"- {prereq}")
    
    lines.extend(["", "### Installation", "", "```bash"])
    for cmd in doc.install_commands:
        lines.append(cmd)
    lines.extend(["```", "", "### Running", "", "```bash", doc.run_command, "```", ""])
    
    if doc.usage_examples:
        lines.extend(["## Usage Examples", ""])
        for example in doc.usage_examples:
            lines.append(f"```bash\n{example}\n```")
            lines.append("")
    
    if doc.env_variables:
        lines.extend(["## Configuration", "", "Environment variables:", ""])
        for env in doc.env_variables:
            lines.append(f"- `{env}`")
        lines.append("")
    
    for section in doc.additional_sections:
        lines.extend([f"## {section.heading}", "", section.content, ""])
    
    lines.extend([
        "## License",
        "",
        doc.license,
        "",
        "---",
        "",
        f"*{doc.author}*",
    ])
    
    return "\n".join(lines)


def render_api_docs(doc: APIDocument) -> str:
    """Render APIDocument to markdown."""
    lines = [
        f"# {doc.api_title}",
        "",
        f"**Version:** {doc.api_version}",
        f"**Base URL:** `{doc.base_url}`",
        "",
        "## Overview",
        "",
        doc.description,
        "",
        "## Authentication",
        "",
        doc.auth_description,
        "",
        "## Endpoints",
        "",
    ]
    
    for endpoint in doc.endpoints:
        lines.extend([
            f"### {endpoint.method} {endpoint.path}",
            "",
            f"**{endpoint.summary}**",
            "",
            endpoint.description,
            "",
        ])
        
        if endpoint.path_parameters:
            lines.append("**Path Parameters:**")
            for param in endpoint.path_parameters:
                lines.append(f"- {param}")
            lines.append("")
        
        if endpoint.query_parameters:
            lines.append("**Query Parameters:**")
            for param in endpoint.query_parameters:
                lines.append(f"- {param}")
            lines.append("")
        
        if endpoint.request_body_description:
            lines.extend([
                "**Request Body:**",
                "",
                endpoint.request_body_description,
                "",
            ])
            if endpoint.request_body_example:
                lines.extend(["```json", endpoint.request_body_example, "```", ""])
        
        lines.extend([
            "**Response:**",
            "",
            f"- `{endpoint.success_response_code}`: {endpoint.success_response_description}",
        ])
        
        for err in endpoint.error_responses:
            lines.append(f"- {err}")
        
        lines.append("")
    
    if doc.common_error_codes:
        lines.extend(["## Common Error Codes", ""])
        for code in doc.common_error_codes:
            lines.append(f"- {code}")
        lines.append("")
    
    return "\n".join(lines)


def render_user_guide(doc: UserGuideDocument) -> str:
    """Render UserGuideDocument to markdown."""
    lines = [
        f"# {doc.title}",
        "",
        doc.introduction,
        "",
        f"**Target Audience:** {doc.target_audience}",
        "",
        "---",
        "",
    ]
    
    for section in doc.sections:
        lines.extend([f"## {section.title}", "", section.content, ""])
        if section.steps:
            for i, step in enumerate(section.steps, 1):
                lines.append(f"{i}. {step}")
            lines.append("")
    
    if doc.faq:
        lines.extend(["## Frequently Asked Questions", ""])
        for item in doc.faq:
            lines.append(f"- {item}")
        lines.append("")
    
    if doc.troubleshooting:
        lines.extend(["## Troubleshooting", ""])
        for item in doc.troubleshooting:
            lines.append(f"- {item}")
        lines.append("")
    
    return "\n".join(lines)


def render_runbook(doc: DeploymentRunbook) -> str:
    """Render DeploymentRunbook to markdown."""
    lines = [
        f"# {doc.title}",
        "",
        f"**Target Environment:** {doc.target_environment}",
        "",
        "## Prerequisites",
        "",
    ]
    
    for prereq in doc.prerequisites:
        lines.append(f"- {prereq}")
    
    lines.extend(["", "## Deployment Steps", ""])
    
    for step in doc.deployment_steps:
        lines.extend([
            f"### Step {step.step_number}: {step.title}",
            "",
            step.description,
            "",
        ])
        if step.commands:
            lines.append("```bash")
            for cmd in step.commands:
                lines.append(cmd)
            lines.extend(["```", ""])
        if step.notes:
            lines.extend([f"**Note:** {step.notes}", ""])
    
    if doc.verification_steps:
        lines.extend(["## Verification", ""])
        for i, step in enumerate(doc.verification_steps, 1):
            lines.append(f"{i}. {step}")
        lines.append("")
    
    if doc.rollback_steps:
        lines.extend(["## Rollback Procedure", ""])
        for i, step in enumerate(doc.rollback_steps, 1):
            lines.append(f"{i}. {step}")
        lines.append("")
    
    if doc.escalation_contacts:
        lines.extend(["## Escalation Contacts", ""])
        for contact in doc.escalation_contacts:
            lines.append(f"- {contact}")
        lines.append("")
    
    return "\n".join(lines)


# =============================================================================
# FALLBACK RENDERERS
# =============================================================================

def render_fallback_readme(requirements: dict, architecture: dict, code_files: list) -> str:
    """Generate basic README when structured output fails."""
    project_name = requirements.get("project_name", "Project")
    project_desc = requirements.get("project_description", "A software project.")
    tech = architecture.get("technology_stack", {})
    
    lines = [
        f"# {project_name}",
        "",
        project_desc,
        "",
        "## Getting Started",
        "",
        "### Prerequisites",
        "",
        "- Python 3.11+",
        "- Docker (optional)",
        "",
        "### Installation",
        "",
        "```bash",
        "pip install -r requirements.txt",
        "```",
        "",
        "### Running",
        "",
        "```bash",
        "python src/main.py",
        "```",
        "",
        "## Project Structure",
        "",
    ]
    
    for path in sorted(code_files)[:20]:
        lines.append(f"- `{path}`")
    
    lines.extend([
        "",
        "## Technology Stack",
        "",
    ])
    
    if tech.get("languages"):
        lines.append(f"- **Languages:** {', '.join(tech['languages'])}")
    if tech.get("frameworks"):
        lines.append(f"- **Frameworks:** {', '.join(tech['frameworks'])}")
    if tech.get("databases"):
        lines.append(f"- **Databases:** {', '.join(tech['databases'])}")
    
    lines.extend([
        "",
        "## License",
        "",
        "MIT",
    ])
    
    return "\n".join(lines)


def render_fallback_api_docs(requirements: dict, architecture: dict) -> str:
    """Generate basic API docs when structured output fails."""
    project_name = requirements.get("project_name", "Project")
    interfaces = architecture.get("interfaces", [])
    
    lines = [
        f"# {project_name} - API Documentation",
        "",
        "## Overview",
        "",
        f"API documentation for {project_name}.",
        "",
        "## Endpoints",
        "",
    ]
    
    if interfaces:
        for iface in interfaces:
            lines.extend([
                f"### {iface.get('name', 'Endpoint')}",
                "",
                f"- **Type:** {iface.get('type', 'REST')}",
                f"- **Endpoint:** `{iface.get('endpoint', '/api/...')}`",
                f"- **Methods:** {', '.join(iface.get('methods', ['GET']))}",
                "",
            ])
    else:
        lines.append("No endpoints documented yet.")
    
    return "\n".join(lines)


async def brad_agent(state: WorkflowState) -> WorkflowState:
    """
    Brad: Infrastructure Engineer
    Deploys the application.
    """
    log = get_agent_logger("BRAD")
    emit_progress("BRAD", "STARTED", "Creating deployment configuration")
    t0 = time.time()

    state["current_agent"] = "brad"

    prompt = ChatPromptTemplate.from_messages([
        ("system", BRAD_SYSTEM_PROMPT),
        ("human", """Create deployment configuration for this project:

ARCHITECTURE:
{architecture}

CODE FILES:
{code}

TEST RESULTS:
{test_results}

Create Docker and/or GCP deployment configuration.

Output valid JSON matching the DeploymentSpec schema with 'files' dict."""),
    ])

    log.info("Sending prompt to LLM...")

    messages = prompt.format_messages(
        architecture=safe_json_dumps(state.get("architecture", {}), indent=2),
        code=safe_json_dumps(state.get("code_artifacts", {}), indent=2),
        test_results=safe_json_dumps(state.get("test_results", {}), indent=2),
    )

    response = await llm.ainvoke(messages)
    log.info("LLM responded (%d chars) in %.1fs", len(response.content), time.time() - t0)
    log.debug("Raw LLM response:\n%s", response.content[:2000])

    try:
        content = extract_json_from_response(response.content)
        deploy_dict = json.loads(content)
        deploy_dict["deployer"] = "Brad"
        deploy_dict["deployed"] = True  # Simulated deployment
        deploy_dict["deployed_at"] = datetime.now().isoformat()

        if "files" in deploy_dict:
            state["code_artifacts"].update(deploy_dict["files"])

        deployment = DeploymentSpec(**deploy_dict)
        state["deployment"] = deployment.model_dump()
        state["current_phase"] = "complete"

        detail = f"Target: {deployment.deployment_target}, Env: {deployment.environment}"
        if deployment.deployment_url:
            detail += f", URL: {deployment.deployment_url}"
        emit_progress("BRAD", "COMPLETED", detail)

        project_name = state.get("requirements", {}).get("project_name", "Project")
        notify_milestone(
            milestone=f"Deployment complete ({deployment.deployment_target})",
            project_name=project_name,
        )

    except Exception as e:
        state["error"] = f"Brad failed deployment: {str(e)}"
        log.error("Error: %s\n%s", state["error"], traceback.format_exc())
        emit_progress("BRAD", "ERROR", state["error"])

        project_name = state.get("requirements", {}).get("project_name", "Project")
        notify_critical(
            title="Deployment FAILED",
            details=str(e),
            project_name=project_name,
        )

    return state


async def warren_agent(state: WorkflowState) -> WorkflowState:
    """
    Warren: PM / Traffic Cop
    Provides project status and handles escalations.
    """
    log = get_agent_logger("WARREN")
    emit_progress("WARREN", "STARTED", "Updating project status")

    # Determine agent statuses
    agent_statuses = []

    agents = ["chloe", "kurt", "matt", "tim", "paul", "roger", "jon", "rick", "brad"]
    for agent in agents:
        status = "idle"
        if agent == state.get("current_agent"):
            status = "working"
        elif state.get(f"{agent}_complete"):
            status = "complete"

        agent_statuses.append({
            "agent_name": agent.capitalize(),
            "current_phase": state.get("current_phase", "unknown"),
            "status": status,
            "current_task": None,
        })

    # Determine health
    health = "green"
    if state.get("error"):
        health = "red"
    elif state.get("escalations"):
        pending = [e for e in state["escalations"] if not e.get("resolved")]
        if any(e.get("severity") in ["critical", "blocker"] for e in pending):
            health = "red"
        elif pending:
            health = "yellow"

    project_status = ProjectStatus(
        project_name=state.get("requirements", {}).get("project_name", "Unnamed Project"),
        current_phase=state.get("current_phase", "pre_pdr"),
        agent_statuses=[AgentStatus(**s) for s in agent_statuses],
        escalations=[Escalation(**e) for e in state.get("escalations", [])],
        pending_escalations=len([e for e in state.get("escalations", []) if not e.get("resolved")]),
        health=health,
        summary=f"Project is in {state.get('current_phase', 'pre_pdr')} phase. Health: {health}",
    )

    state["project_status"] = project_status.model_dump()

    log.info("Phase: %s | Health: %s | Pending escalations: %d",
             project_status.current_phase, project_status.health,
             project_status.pending_escalations)

    # === NOTIFICATIONS ===
    project_name = state.get("requirements", {}).get("project_name", "Project")

    pending_escalations = [e for e in state.get("escalations", []) if not e.get("resolved")]
    for escalation in pending_escalations:
        severity = escalation.get("severity", "").lower()
        if severity in ["critical", "blocker"] and not escalation.get("notified"):
            notify_blocker(
                blocker=escalation.get("description", escalation.get("title", "Unknown blocker")),
                from_agent=escalation.get("from_agent", "Unknown"),
                project_name=project_name,
            )
            escalation["notified"] = True

    emit_progress("WARREN", "COMPLETED",
                  f"Phase: {project_status.current_phase}, Health: {project_status.health}")
    return state


# =============================================================================
# ROUTING FUNCTIONS
# =============================================================================

def route_after_pdr_gate(state: WorkflowState) -> str:
    """Routes after PDR gate based on approval status."""
    if state.get("pdr_approved"):
        return "paul"
    elif state.get("pdr_route_to") == "chloe":
        return "chloe"
    elif state.get("pdr_route_to") == "matt":
        return "matt"
    else:
        return END


def route_after_tests(state: WorkflowState) -> str:
    """Routes after tests based on results."""
    test_results = state.get("test_results", {})
    if test_results.get("all_passed") or test_results.get("can_proceed", True):
        return "tim_post"
    else:
        # Could route back to Paul for fixes
        return "tim_post"  # For now, continue anyway


def should_continue(state: WorkflowState) -> str:
    """Determines if workflow should continue or end."""
    if state.get("error"):
        return END
    if state.get("current_phase") == "complete":
        return END
    return "continue"


# =============================================================================
# GRAPH CONSTRUCTION
# =============================================================================

def build_workflow() -> StateGraph:
    """Builds the complete LangGraph workflow."""
    
    # Create graph
    workflow = StateGraph(WorkflowState)
    
    # Add Pre-PDR nodes
    workflow.add_node("chloe", chloe_agent)
    workflow.add_node("matt", matt_agent)
    workflow.add_node("tim_pre", tim_pre_pdr_agent)
    workflow.add_node("assemble_pdr", assemble_pdr_package)
    workflow.add_node("pdr_gate", pdr_gate)
    
    # Add Post-PDR nodes
    workflow.add_node("paul", paul_agent)
    workflow.add_node("roger", roger_agent)
    workflow.add_node("jon", jon_agent)
    workflow.add_node("tim_post", tim_post_pdr_agent)
    workflow.add_node("rick", rick_agent)
    workflow.add_node("brad", brad_agent)
    
    # Add Warren (can be called at any point)
    workflow.add_node("warren", warren_agent)
    
    # Add Kurt (researcher)
    workflow.add_node("kurt", kurt_agent)
    
    # Define Pre-PDR edges
    # Chloe -> Kurt (research) -> Matt -> Tim
    workflow.add_edge(START, "chloe")
    workflow.add_edge("chloe", "kurt")
    workflow.add_edge("kurt", "matt")
    workflow.add_edge("matt", "tim_pre")
    workflow.add_edge("tim_pre", "assemble_pdr")
    workflow.add_edge("assemble_pdr", "pdr_gate")
    
    # PDR Gate routing
    workflow.add_conditional_edges(
        "pdr_gate",
        route_after_pdr_gate,
        {
            "paul": "paul",
            "chloe": "chloe",
            "matt": "matt",
            END: END,
        }
    )
    
    # Define Post-PDR edges
    workflow.add_edge("paul", "roger")
    workflow.add_edge("roger", "jon")
    
    # After tests, route based on results
    workflow.add_conditional_edges(
        "jon",
        route_after_tests,
        {
            "tim_post": "tim_post",
        }
    )
    
    workflow.add_edge("tim_post", "rick")
    workflow.add_edge("rick", "brad")
    workflow.add_edge("brad", "warren")
    workflow.add_edge("warren", END)
    
    return workflow


# =============================================================================
# ARTIFACT PERSISTENCE
# =============================================================================

def save_artifacts(state: WorkflowState, output_base: str = "output") -> str:
    """
    Save all generated artifacts to disk.
    
    Args:
        state: Final workflow state containing all artifacts
        output_base: Base directory for output (default: "output")
    
    Returns:
        Path to the output directory
    """
    from pathlib import Path
    
    # Create timestamped output directory
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    project_name = state.get("requirements", {}).get("project_name", "project")
    project_name = project_name.replace(" ", "_").lower()
    output_dir = Path(output_base) / f"{project_name}_{timestamp}"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    save_log = get_agent_logger("SAVE")
    save_log.info("Saving artifacts to: %s", output_dir)
    
    # 1. Save code artifacts
    code_artifacts = state.get("code_artifacts", {})
    if code_artifacts:
        save_log.info("Saving %d code files...", len(code_artifacts))
        for file_path, content in code_artifacts.items():
            full_path = output_dir / file_path
            full_path.parent.mkdir(parents=True, exist_ok=True)
            try:
                full_path.write_text(content, encoding="utf-8")
                save_log.debug("  Saved %s", file_path)
            except Exception as e:
                save_log.error("  Failed to save %s: %s", file_path, e)

    # 2. Save requirements document
    requirements = state.get("requirements")
    if requirements:
        save_log.info("Saving requirements...")
        req_path = output_dir / "docs" / "requirements.json"
        req_path.parent.mkdir(parents=True, exist_ok=True)
        req_path.write_text(safe_json_dumps(requirements, indent=2), encoding="utf-8")
        md_path = output_dir / "docs" / "REQUIREMENTS.md"
        md_content = generate_requirements_markdown(requirements)
        md_path.write_text(md_content, encoding="utf-8")

    # 3. Save architecture document
    architecture = state.get("architecture")
    if architecture:
        save_log.info("Saving architecture...")
        arch_path = output_dir / "docs" / "architecture.json"
        arch_path.parent.mkdir(parents=True, exist_ok=True)
        arch_path.write_text(safe_json_dumps(architecture, indent=2), encoding="utf-8")
        md_path = output_dir / "docs" / "ARCHITECTURE.md"
        md_content = generate_architecture_markdown(architecture)
        md_path.write_text(md_content, encoding="utf-8")

    # 3.5 Save research report
    research = state.get("research")
    if research:
        save_log.info("Saving research report...")
        research_path = output_dir / "docs" / "research_report.json"
        research_path.parent.mkdir(parents=True, exist_ok=True)
        research_path.write_text(safe_json_dumps(research, indent=2), encoding="utf-8")
        md_path = output_dir / "docs" / "RESEARCH.md"
        md_content = generate_research_markdown(research)
        md_path.write_text(md_content, encoding="utf-8")

    # 4. Save PDR package
    pdr_package = state.get("pdr_package")
    if pdr_package:
        save_log.info("Saving PDR package...")
        pdr_path = output_dir / "docs" / "pdr_package.json"
        pdr_path.parent.mkdir(parents=True, exist_ok=True)
        pdr_path.write_text(safe_json_dumps(pdr_package, indent=2), encoding="utf-8")

    # 4.5 Build and save traceability matrix (cross-walk)
    if requirements and architecture:
        save_log.info("Building traceability matrix...")
        traceability_matrix = build_traceability_matrix(state)

        trace_path = output_dir / "docs" / "traceability_matrix.json"
        trace_path.parent.mkdir(parents=True, exist_ok=True)
        trace_path.write_text(safe_json_dumps(traceability_matrix, indent=2), encoding="utf-8")

        trace_md_path = output_dir / "docs" / "TRACEABILITY.md"
        trace_md_content = generate_traceability_markdown(traceability_matrix)
        trace_md_path.write_text(trace_md_content, encoding="utf-8")

        coverage = traceability_matrix.get("coverage", {})
        save_log.info("Coverage: Architecture=%s%%, Implementation=%s%%, Tests=%s%%",
                      coverage.get('architecture_coverage', 0),
                      coverage.get('implementation_coverage', 0),
                      coverage.get('test_coverage', 0))

        state["traceability_matrix"] = traceability_matrix

    # 5. Save test results
    test_results = state.get("test_results")
    if test_results:
        test_path = output_dir / "docs" / "test_results.json"
        test_path.parent.mkdir(parents=True, exist_ok=True)
        test_path.write_text(safe_json_dumps(test_results, indent=2), encoding="utf-8")

    # 6. Save code review
    code_review = state.get("code_review")
    if code_review:
        review_path = output_dir / "docs" / "code_review.json"
        review_path.parent.mkdir(parents=True, exist_ok=True)
        review_path.write_text(safe_json_dumps(code_review, indent=2), encoding="utf-8")

    # 7. Save governance reviews
    for phase in ["pre_pdr_governance", "post_pdr_governance"]:
        gov_review = state.get(phase)
        if gov_review:
            gov_path = output_dir / "docs" / f"{phase}.json"
            gov_path.write_text(safe_json_dumps(gov_review, indent=2), encoding="utf-8")

    # 8. Save deployment spec
    deployment = state.get("deployment")
    if deployment:
        deploy_path = output_dir / "docs" / "deployment.json"
        deploy_path.parent.mkdir(parents=True, exist_ok=True)
        deploy_path.write_text(safe_json_dumps(deployment, indent=2), encoding="utf-8")

    # 9. Save project status
    project_status = state.get("project_status")
    if project_status:
        status_path = output_dir / "docs" / "project_status.json"
        status_path.parent.mkdir(parents=True, exist_ok=True)
        status_path.write_text(safe_json_dumps(project_status, indent=2), encoding="utf-8")

    # 10. Generate summary README
    readme_path = output_dir / "README.md"
    readme_content = generate_project_readme(state)
    readme_path.write_text(readme_content, encoding="utf-8")

    save_log.info("All artifacts saved to %s", output_dir)
    return str(output_dir)


def generate_requirements_markdown(requirements: dict) -> str:
    """Generate markdown documentation from requirements."""
    lines = [
        f"# {requirements.get('project_name', 'Project')} - Requirements",
        "",
        "## Overview",
        requirements.get('project_description', 'No description provided.'),
        "",
        "## Business Objectives",
    ]
    
    for obj in requirements.get('business_objectives', []):
        lines.append(f"- {obj}")
    
    lines.extend(["", "## Requirements", ""])
    
    for req in requirements.get('requirements', []):
        lines.append(f"### {req.get('id', 'REQ-XXX')}: {req.get('title', 'Untitled')}")
        lines.append(f"**Type:** {req.get('type', 'unknown')} | **Priority:** {req.get('priority', 'medium')}")
        lines.append("")
        lines.append(req.get('description', ''))
        lines.append("")
        if req.get('acceptance_criteria'):
            lines.append("**Acceptance Criteria:**")
            for ac in req['acceptance_criteria']:
                lines.append(f"- {ac}")
            lines.append("")
    
    lines.extend(["", "## User Stories", ""])
    
    for story in requirements.get('user_stories', []):
        lines.append(f"### {story.get('id', 'US-XXX')}")
        lines.append(f"As a **{story.get('as_a', '...')}**, I want **{story.get('i_want', '...')}** so that **{story.get('so_that', '...')}**")
        lines.append("")
    
    lines.extend(["", "## Constraints", ""])
    constraints = requirements.get('constraints', {})
    if constraints.get('technology'):
        lines.append(f"**Technology:** {', '.join(constraints['technology'])}")
    if constraints.get('budget'):
        lines.append(f"**Budget:** {constraints['budget']}")
    if constraints.get('timeline'):
        lines.append(f"**Timeline:** {constraints['timeline']}")
    
    return "\n".join(lines)


def generate_architecture_markdown(architecture: dict) -> str:
    """Generate markdown documentation from architecture."""
    lines = [
        "# Architecture Documentation",
        "",
        f"**Version:** {architecture.get('requirements_version', '1.0')}",
        "",
        "## Components",
        "",
    ]
    
    for comp in architecture.get('components', []):
        lines.append(f"### {comp.get('id', 'COMP-XXX')}: {comp.get('name', 'Unnamed')}")
        lines.append(f"**Type:** {comp.get('type', 'unknown')}")
        lines.append("")
        lines.append(comp.get('description', ''))
        lines.append("")
        if comp.get('technology_stack'):
            lines.append(f"**Technology:** {', '.join(comp['technology_stack'])}")
        if comp.get('dependencies'):
            lines.append(f"**Dependencies:** {', '.join(comp['dependencies'])}")
        lines.append("")
    
    lines.extend(["", "## Technology Stack", ""])
    tech = architecture.get('technology_stack', {})
    if tech.get('languages'):
        lines.append(f"**Languages:** {', '.join(tech['languages'])}")
    if tech.get('frameworks'):
        lines.append(f"**Frameworks:** {', '.join(tech['frameworks'])}")
    if tech.get('databases'):
        lines.append(f"**Databases:** {', '.join(tech['databases'])}")
    if tech.get('cloud_services'):
        lines.append(f"**Cloud Services:** {', '.join(tech['cloud_services'])}")
    
    lines.extend(["", "## Architecture Decisions", ""])
    for adr in architecture.get('architecture_decisions', []):
        lines.append(f"### {adr.get('id', 'ADR-XXX')}: {adr.get('title', 'Untitled')}")
        lines.append(f"**Status:** {adr.get('status', 'proposed')}")
        lines.append("")
        lines.append(f"**Context:** {adr.get('context', '')}")
        lines.append("")
        lines.append(f"**Decision:** {adr.get('decision', '')}")
        lines.append("")
    
    return "\n".join(lines)


def generate_research_markdown(research: dict) -> str:
    """Generate markdown documentation from research report."""
    lines = [
        f"# {research.get('title', 'Research Report')}",
        "",
        f"**Objective:** {research.get('objective', 'Technical research')}",
        f"**Requested by:** {research.get('requested_by', 'N/A')}",
        f"**Researcher:** {research.get('researcher', 'Kurt')}",
        "",
        "## Executive Summary",
        "",
        research.get('executive_summary', 'No summary available.'),
        "",
    ]
    
    # Recommendations
    recommendations = research.get('recommendations', [])
    if recommendations:
        lines.extend(["## Recommendations", ""])
        for rec in recommendations:
            lines.append(f"- {rec}")
        lines.append("")
    
    # Architecture implications
    arch_implications = research.get('architecture_implications', [])
    if arch_implications:
        lines.extend(["## Architecture Implications", ""])
        for impl in arch_implications:
            lines.append(f"- {impl}")
        lines.append("")
    
    # Research topics
    topics = research.get('topics', [])
    if topics:
        lines.extend(["## Research Topics", ""])
        for topic in topics:
            if isinstance(topic, dict):
                lines.append(f"### {topic.get('query', 'Topic')}")
                lines.append(f"*Context: {topic.get('context', 'N/A')}*")
                lines.append("")
    
    # Findings
    findings = research.get('findings', [])
    if findings:
        lines.extend(["## Key Findings", ""])
        for finding in findings:
            if isinstance(finding, dict):
                lines.append(f"### {finding.get('topic', 'Finding')}")
                synthesis = finding.get('synthesis', {})
                if isinstance(synthesis, dict):
                    key_findings = synthesis.get('key_findings', [])
                    for kf in key_findings:
                        lines.append(f"- {kf}")
                    rec_approach = synthesis.get('recommended_approach', '')
                    if rec_approach:
                        lines.append(f"\n**Recommended Approach:** {rec_approach}")
                    confidence = synthesis.get('confidence_level', '')
                    if confidence:
                        lines.append(f"**Confidence:** {confidence}")
                lines.append("")
    
    # Sources
    sources = research.get('sources', [])
    if sources:
        lines.extend(["## Sources", ""])
        for source in sources[:20]:  # Limit to 20
            if isinstance(source, dict):
                title = source.get('title', 'Untitled')
                url = source.get('url', '')
                source_type = source.get('type', 'web')
                if url:
                    lines.append(f"- [{title}]({url}) *({source_type})*")
                else:
                    lines.append(f"- {title} *({source_type})*")
        lines.append("")
    
    # Risks
    risks = research.get('risks_identified', [])
    if risks:
        lines.extend(["## Risks Identified", ""])
        for risk in risks:
            lines.append(f"- {risk}")
        lines.append("")
    
    # Areas needing more research
    more_research = research.get('areas_needing_more_research', [])
    if more_research:
        lines.extend(["## Areas Needing More Research", ""])
        for area in more_research:
            lines.append(f"- {area}")
        lines.append("")
    
    lines.extend([
        "---",
        "",
        "*Research conducted by Kurt, Technical Researcher*",
    ])
    
    return "\n".join(lines)


def build_traceability_matrix(state: WorkflowState) -> dict:
    """
    Build the traceability matrix from workflow state.
    
    This creates the cross-walk from:
    Requirements -> Components -> Code -> Tests -> Capabilities
    """
    requirements_data = state.get("requirements", {})
    architecture_data = state.get("architecture", {})
    test_results_data = state.get("test_results", {})
    code_artifacts = state.get("code_artifacts", {})
    
    project_name = requirements_data.get("project_name", "Project")
    
    # Extract all requirement IDs
    requirements = requirements_data.get("requirements", [])
    req_map = {r.get("id"): r for r in requirements if r.get("id")}
    
    # Extract components with their related requirements
    components = architecture_data.get("components", [])
    comp_map = {c.get("id"): c for c in components if c.get("id")}
    
    # Map requirement -> components
    req_to_components = {}
    for comp in components:
        comp_id = comp.get("id")
        for req_id in comp.get("related_requirements", []):
            if req_id not in req_to_components:
                req_to_components[req_id] = []
            req_to_components[req_id].append({
                "id": comp_id,
                "name": comp.get("name", "Unknown"),
                "status": "implemented" if code_artifacts else "designed"
            })
    
    # Extract test cases with their related requirements
    test_cases = test_results_data.get("test_cases", [])
    req_to_tests = {}
    for test in test_cases:
        req_id = test.get("related_requirement")
        if req_id:
            if req_id not in req_to_tests:
                req_to_tests[req_id] = []
            req_to_tests[req_id].append({
                "id": test.get("id"),
                "name": test.get("name"),
                "status": test.get("status", "unknown")
            })
    
    # Build trace links
    links = []
    
    # Requirement -> Component links
    for comp in components:
        for req_id in comp.get("related_requirements", []):
            links.append({
                "source_type": "requirement",
                "source_id": req_id,
                "target_type": "component",
                "target_id": comp.get("id"),
                "link_type": "implements",
                "rationale": f"Component {comp.get('name')} implements {req_id}"
            })
    
    # Component -> Code links (infer from code file paths)
    for file_path in code_artifacts.keys():
        # Try to match file to component by name
        for comp in components:
            comp_name_lower = comp.get("name", "").lower().replace(" ", "_")
            if comp_name_lower and comp_name_lower in file_path.lower():
                links.append({
                    "source_type": "component",
                    "source_id": comp.get("id"),
                    "target_type": "code",
                    "target_id": file_path,
                    "link_type": "implemented_by",
                    "rationale": f"Code file {file_path} implements component"
                })
    
    # Requirement -> Test links
    for test in test_cases:
        req_id = test.get("related_requirement")
        if req_id:
            links.append({
                "source_type": "test",
                "source_id": test.get("id"),
                "target_type": "requirement",
                "target_id": req_id,
                "link_type": "verifies",
                "rationale": f"Test verifies requirement {req_id}"
            })
    
    # Build per-requirement traces
    requirement_traces = []
    for req_id, req in req_map.items():
        components_for_req = req_to_components.get(req_id, [])
        tests_for_req = req_to_tests.get(req_id, [])
        
        # Find code files for these components
        code_files = []
        for comp_info in components_for_req:
            comp_name_lower = comp_info.get("name", "").lower().replace(" ", "_")
            for file_path in code_artifacts.keys():
                if comp_name_lower and comp_name_lower in file_path.lower():
                    code_files.append(file_path)
        
        has_arch = len(components_for_req) > 0
        has_impl = len(code_files) > 0
        has_tests = len(tests_for_req) > 0
        is_verified = has_tests and all(t.get("status") == "passed" for t in tests_for_req)
        
        requirement_traces.append({
            "requirement_id": req_id,
            "requirement_title": req.get("title", "Unknown"),
            "components": components_for_req,
            "code_files": list(set(code_files)),
            "tests": tests_for_req,
            "capabilities": [],  # To be populated by user/agent
            "has_architecture": has_arch,
            "has_implementation": has_impl,
            "has_tests": has_tests,
            "is_verified": is_verified,
        })
    
    # Calculate coverage stats
    total_reqs = len(req_map)
    reqs_with_arch = sum(1 for t in requirement_traces if t["has_architecture"])
    reqs_with_impl = sum(1 for t in requirement_traces if t["has_implementation"])
    reqs_with_tests = sum(1 for t in requirement_traces if t["has_tests"])
    reqs_verified = sum(1 for t in requirement_traces if t["is_verified"])
    
    # Find gaps
    untraceable = [t["requirement_id"] for t in requirement_traces if not t["has_architecture"]]
    untested = [t["requirement_id"] for t in requirement_traces if not t["has_tests"]]
    
    # Find orphan components (no requirements linked)
    orphan_components = [
        c.get("id") for c in components 
        if not c.get("related_requirements")
    ]
    
    matrix = {
        "project_name": project_name,
        "generated_at": datetime.now().isoformat(),
        "links": links,
        "requirement_traces": requirement_traces,
        "capabilities": [],  # User-defined capabilities
        "total_requirements": total_reqs,
        "requirements_with_architecture": reqs_with_arch,
        "requirements_with_implementation": reqs_with_impl,
        "requirements_with_tests": reqs_with_tests,
        "requirements_verified": reqs_verified,
        "untraceable_requirements": untraceable,
        "orphan_components": orphan_components,
        "untested_requirements": untested,
        "coverage": {
            "architecture_coverage": round(reqs_with_arch / total_reqs * 100, 1) if total_reqs else 0,
            "implementation_coverage": round(reqs_with_impl / total_reqs * 100, 1) if total_reqs else 0,
            "test_coverage": round(reqs_with_tests / total_reqs * 100, 1) if total_reqs else 0,
            "verification_coverage": round(reqs_verified / total_reqs * 100, 1) if total_reqs else 0,
        }
    }
    
    return matrix


def generate_traceability_markdown(matrix: dict) -> str:
    """Generate markdown from traceability matrix."""
    lines = [
        f"# {matrix.get('project_name', 'Project')} - Traceability Matrix",
        "",
        f"*Generated: {matrix.get('generated_at', 'Unknown')}*",
        "",
        "## Coverage Summary",
        "",
        "| Metric | Count | Coverage |",
        "|--------|-------|----------|",
    ]
    
    coverage = matrix.get("coverage", {})
    total = matrix.get("total_requirements", 0)
    
    lines.append(f"| Requirements | {total} | - |")
    lines.append(f"| With Architecture | {matrix.get('requirements_with_architecture', 0)} | {coverage.get('architecture_coverage', 0)}% |")
    lines.append(f"| With Implementation | {matrix.get('requirements_with_implementation', 0)} | {coverage.get('implementation_coverage', 0)}% |")
    lines.append(f"| With Tests | {matrix.get('requirements_with_tests', 0)} | {coverage.get('test_coverage', 0)}% |")
    lines.append(f"| Verified | {matrix.get('requirements_verified', 0)} | {coverage.get('verification_coverage', 0)}% |")
    
    lines.extend([
        "",
        "## Requirements Cross-Walk",
        "",
    ])
    
    for trace in matrix.get("requirement_traces", []):
        req_id = trace.get("requirement_id")
        title = trace.get("requirement_title")
        
        status_icons = ""
        status_icons += "[A]" if trace.get("has_architecture") else "[_]"
        status_icons += "[I]" if trace.get("has_implementation") else "[_]"
        status_icons += "[T]" if trace.get("has_tests") else "[_]"
        status_icons += "[V]" if trace.get("is_verified") else "[_]"
        
        lines.append(f"### {req_id}: {title} {status_icons}")
        lines.append("")
        
        # Components
        components = trace.get("components", [])
        if components:
            lines.append("**Components:**")
            for comp in components:
                lines.append(f"- `{comp.get('id')}`: {comp.get('name')} ({comp.get('status')})")
        else:
            lines.append("**Components:** None mapped")
        lines.append("")
        
        # Code files
        code_files = trace.get("code_files", [])
        if code_files:
            lines.append("**Code:**")
            for f in code_files:
                lines.append(f"- `{f}`")
        lines.append("")
        
        # Tests
        tests = trace.get("tests", [])
        if tests:
            lines.append("**Tests:**")
            for test in tests:
                status_icon = "[PASS]" if test.get("status") == "passed" else "[FAIL]"
                lines.append(f"- {status_icon} `{test.get('id')}`: {test.get('name')}")
        else:
            lines.append("**Tests:** None")
        lines.append("")
    
    # Gaps section
    untraceable = matrix.get("untraceable_requirements", [])
    untested = matrix.get("untested_requirements", [])
    orphans = matrix.get("orphan_components", [])
    
    if untraceable or untested or orphans:
        lines.extend([
            "## Coverage Gaps",
            "",
        ])
        
        if untraceable:
            lines.append("### Requirements Without Architecture")
            for req_id in untraceable:
                lines.append(f"- [WARN] {req_id}")
            lines.append("")
        
        if untested:
            lines.append("### Requirements Without Tests")
            for req_id in untested:
                lines.append(f"- [WARN] {req_id}")
            lines.append("")
        
        if orphans:
            lines.append("### Orphan Components (No Requirements)")
            for comp_id in orphans:
                lines.append(f"- [WARN] {comp_id}")
            lines.append("")
    
    lines.extend([
        "---",
        "*Legend: [A] Architecture | [I] Implementation | [T] Tests | [V] Verified*",
    ])
    
    return "\n".join(lines)


def generate_project_readme(state: WorkflowState) -> str:
    """Generate a project README from the workflow state."""
    requirements = state.get('requirements', {})
    architecture = state.get('architecture', {})
    test_results = state.get('test_results', {})
    deployment = state.get('deployment', {})
    
    project_name = requirements.get('project_name', 'Generated Project')
    
    lines = [
        f"# {project_name}",
        "",
        requirements.get('project_description', 'Auto-generated project.'),
        "",
        "---",
        "",
        "## Quick Start",
        "",
        "```bash",
        "# Install dependencies",
        "pip install -r requirements.txt",
        "",
        "# Run the application",
        "python src/main.py",
        "```",
        "",
        "## Project Structure",
        "",
        "```",
    ]
    
    # List code files
    code_artifacts = state.get('code_artifacts', {})
    for path in sorted(code_artifacts.keys()):
        lines.append(f"|-- {path}")
    
    lines.extend([
        "`-- docs/",
        "    |-- requirements.json",
        "    |-- architecture.json",
        "    `-- ...",
        "```",
        "",
        "## Technology Stack",
        "",
    ])
    
    tech = architecture.get('technology_stack', {})
    if tech.get('languages'):
        lines.append(f"- **Languages:** {', '.join(tech['languages'])}")
    if tech.get('frameworks'):
        lines.append(f"- **Frameworks:** {', '.join(tech['frameworks'])}")
    if tech.get('databases'):
        lines.append(f"- **Databases:** {', '.join(tech['databases'])}")
    
    lines.extend(["", "## Test Results", ""])
    if test_results:
        lines.append(f"- **Total Tests:** {test_results.get('total', 0)}")
        lines.append(f"- **Passed:** {test_results.get('passed', 0)}")
        lines.append(f"- **Failed:** {test_results.get('failed', 0)}")
        lines.append(f"- **Coverage:** {test_results.get('coverage_percent', 0)}%")
    else:
        lines.append("No test results available.")
    
    lines.extend(["", "## Deployment", ""])
    if deployment:
        lines.append(f"- **Target:** {deployment.get('deployment_target', 'N/A')}")
        lines.append(f"- **Environment:** {deployment.get('environment', 'N/A')}")
        if deployment.get('deployment_url'):
            lines.append(f"- **URL:** {deployment['deployment_url']}")
    else:
        lines.append("No deployment information available.")
    
    lines.extend([
        "",
        "## Documentation",
        "",
        "- [Requirements](docs/REQUIREMENTS.md)",
        "- [Architecture](docs/ARCHITECTURE.md)",
        "- [PDR Package](docs/pdr_package.json)",
        "- [Test Results](docs/test_results.json)",
        "",
        "---",
        "",
        "*This project was generated by the Multi-Agent Development Team.*",
    ])
    
    return "\n".join(lines)


# =============================================================================
# MAIN EXECUTION
# =============================================================================

async def run_agents(initial_input, use_checkpointer: bool = True) -> WorkflowState:
    """
    Main entry point to run the agent workflow.

    Args:
        initial_input: Either a raw string (CLI usage) or a dict with
                       pre-populated state keys (API usage).
        use_checkpointer: Whether to use memory checkpointing

    Returns:
        Final workflow state with all artifacts
    """
    log = get_agent_logger("SYSTEM")
    log.info("=" * 60)
    log.info("MULTI-AGENT DEVELOPMENT TEAM — WORKFLOW START")
    log.info("Log file: %s", LOG_FILE)
    log.info("=" * 60)

    emit_progress("SYSTEM", "WORKFLOW_START", "Building workflow graph")

    # Build workflow
    workflow = build_workflow()

    # Compile with optional checkpointer
    if use_checkpointer:
        memory = MemorySaver()
        app = workflow.compile(checkpointer=memory)
    else:
        app = workflow.compile()

    # Handle both str and dict inputs (fixes API vs CLI mismatch)
    if isinstance(initial_input, dict):
        # API path — caller already built partial state
        log.info("Received dict input (API mode)")
        initial_state = create_initial_state(initial_input.get("raw_input", ""))
        # Merge any extra keys the caller provided
        for k, v in initial_input.items():
            if k in initial_state and v is not None:
                initial_state[k] = v
    else:
        # CLI path — plain string
        log.info("Received string input (%d chars)", len(initial_input))
        initial_state = create_initial_state(initial_input)

    # Run workflow
    config = {"configurable": {"thread_id": f"run_{datetime.now().strftime('%H%M%S')}"}}

    t0 = time.time()
    try:
        final_state = await app.ainvoke(initial_state, config)

        elapsed = time.time() - t0
        log.info("=" * 60)
        log.info("WORKFLOW COMPLETE in %.1fs", elapsed)
        log.info("=" * 60)
        log.info("Final Phase: %s", final_state.get("current_phase"))
        log.info("PDR Approved: %s", final_state.get("pdr_approved"))
        log.info("Files Created: %d", len(final_state.get("code_artifacts", {})))

        if final_state.get("error"):
            log.warning("Workflow completed with error: %s", final_state["error"])

        emit_progress("SYSTEM", "WORKFLOW_COMPLETE",
                      f"Finished in {elapsed:.1f}s — "
                      f"{len(final_state.get('code_artifacts', {}))} files created")

        # Save artifacts to disk
        output_dir = save_artifacts(final_state)
        log.info("Artifacts saved to: %s", output_dir)

        return final_state

    except Exception as e:
        elapsed = time.time() - t0
        log.critical("Workflow failed after %.1fs: %s\n%s",
                     elapsed, e, traceback.format_exc())
        emit_progress("SYSTEM", "WORKFLOW_ERROR", str(e))
        raise


# Example usage
if __name__ == "__main__":
    sample_input = """
    # Project: Customer Portal API
    
    ## Overview
    Build a REST API for a customer self-service portal. The API should allow
    customers to manage their accounts, view orders, and access support.
    
    ## Key Features
    - User authentication (email/password, OAuth)
    - Profile management
    - Order history and tracking
    - Support ticket creation
    - API key management for developers
    
    ## Technical Requirements
    - Python/FastAPI backend
    - PostgreSQL database
    - Redis for caching
    - Docker deployment
    - 99.9% uptime SLA
    
    ## Compliance
    - GDPR compliant
    - SOC 2 Type II
    - Data encryption at rest and in transit
    
    ## Timeline
    - MVP in 8 weeks
    - Production launch in 12 weeks
    """
    
    asyncio.run(run_agents(sample_input))
