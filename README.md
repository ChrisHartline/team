# Multi-Agent Development Team

A LangGraph-based multi-agent system that orchestrates a complete software development lifecycle, from requirements gathering through deployment.

## Overview

This project implements an autonomous development team consisting of specialized AI agents, each responsible for a specific phase of the software development process. The system uses LangGraph for workflow orchestration and MCP (Model Context Protocol) for agent communication.

## Architecture

```
                    ┌─────────────────┐
                    │     WARREN      │
                    │  (PM - Traffic  │
                    │     Cop)        │
                    └────────┬────────┘
                             │ observes / escalations
                             ▼
┌────────────────────────────────────────────────────────────────┐
│                       PRE-PDR PHASE                            │
│  CHLOE ────► KURT ────► MATT ◄────► TIM                        │
│  (Reqs)    (Research)  (Arch)      (Gov)                       │
│                          │                                     │
│                          ▼                                     │
│                    PDR Artifacts                               │
└────────────────────────────────────────────────────────────────┘
                             │
                             ▼
                   ┌───────────────────┐
                   │    PDR GATE       │
                   │ Human Approval    │
                   └─────────┬─────────┘
                   ┌─────────┴─────────┐
                   │                   │
              [approved]          [rejected]
                   │                   │
                   ▼                   ▼
┌──────────────────────────┐   ┌──────────────────┐
│     POST-PDR PHASE       │   │ Warren routes to │
│                          │   │ Chloe or Matt    │
│  PAUL → ROGER → JON →    │   └──────────────────┘
│  TIM → RICK → BRAD       │
└──────────────────────────┘
```

## Agent Team

| Agent | Role | Responsibilities |
|-------|------|------------------|
| **Chloe** | Requirements Analyst | Customer-facing, requirements gathering, scoping |
| **Kurt** | Technical Researcher | Research via Tavily, arXiv, YouTube, Firecrawl |
| **Matt** | Architect | Component mapping, draw.io diagrams, as-is → to-be |
| **Tim** | Cybersecurity Reviewer | Governance review (Pre-PDR & Post-PDR) |
| **Warren** | PM / Traffic Cop | Supervision, escalation routing, status updates |
| **Paul** | Developer | Software implementation, data modeling |
| **Roger** | Code Reviewer | Code quality review |
| **Jon** | Test Engineer | Testing, requirements verification |
| **Rick** | Documentation | Customer-facing documentation (structured output) |
| **Brad** | Infrastructure Engineer | Docker/GCP deployment |

## Workflow Phases

### Pre-PDR Phase
1. **Chloe** gathers requirements from customer/stakeholder
2. **Matt** creates architecture based on requirements
3. **Tim** reviews requirements and architecture against governance policies
4. If Tim finds conflicts, feedback loops to Chloe for resolution
5. PDR Package is assembled

### PDR Gate (Human-in-the-Loop)
- Human reviews the PDR Package
- **Approve**: Proceed to Post-PDR phase
- **Reject**: Warren routes feedback to Chloe or Matt based on rejection reason

### Post-PDR Phase
1. **Paul** develops software components
2. **Roger** reviews code
3. **Jon** tests code and verifies requirements
4. **Tim** performs security review of code
5. **Rick** creates customer-facing documentation
6. **Brad** deploys to Docker/GCP

## Data Models

All agent interactions are structured using Pydantic models defined in `models.py`:

### Core Models

| Model | Used By | Description |
|-------|---------|-------------|
| `CustomerRequirements` | Chloe | Complete requirements intake |
| `ArchitectureArtifacts` | Matt | Architecture docs, diagrams, ADRs |
| `GovernanceReview` | Tim | Security/compliance findings |
| `PDRPackage` | PDR Gate | Review package with all artifacts |
| `CodeReviewResult` | Roger | Code review findings |
| `TestResults` | Jon | Test execution results |
| `DocumentationPackage` | Rick | Documentation artifacts |
| `DeploymentSpec` | Brad | Deployment configuration |
| `ProjectStatus` | Warren | Overall project status |

## Project Structure

```
team/
├── agents.py                   # LangGraph workflow and agent nodes
├── models/                     # Pydantic data models (organized by use)
│   ├── __init__.py            # Package exports
│   ├── enums.py               # Shared enumerations
│   ├── inputs.py              # Chloe's requirements intake models
│   ├── architecture.py        # Matt's architecture models
│   ├── governance.py          # Tim's governance/security models
│   ├── development.py         # Paul/Roger/Jon development models
│   ├── documentation.py       # Rick's structured document templates
│   ├── deployment.py          # Brad's deployment models
│   ├── supervision.py         # Warren's PM models
│   ├── research.py            # Kurt's research models
│   └── workflow.py            # PDR gate and shared state
├── README.md                   # This file
├── architecture/
│   └── agent_workflow.drawio  # Visual workflow diagram
└── output/                     # Generated project outputs
```

## Installation

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

## Dependencies

- `langgraph` - Workflow orchestration
- `langchain-mcp-adapters` - MCP client integration
- `langchain-core` - Core LangChain components
- `langchain-openai` - OpenAI LLM integration (or substitute)
- `pydantic` - Data validation and models

## Usage

### Option 1: Web UI (Recommended)

Chat with Chloe through a beautiful React interface:

```bash
# Install frontend dependencies
cd frontend
npm install

# Start both servers (Windows)
cd ..
start.bat

# Or manually:
# Terminal 1: python api.py
# Terminal 2: cd frontend && npm run dev
```

Open http://localhost:5173 to start.

### Option 2: CLI

```bash
# Run the full workflow directly
python agents.py
```

### Option 3: Python API

```python
import asyncio
from agents import run_agents

result = asyncio.run(run_agents({
    "user_input": "Build a customer portal API with auth and user management."
}))
```

## Configuration

### Environment Variables

```bash
CLAUDE_API_KEY=your-anthropic-api-key
# Or use ANTHROPIC_API_KEY (both are supported)

# Kurt's research tools
TAVILY_API_KEY=your-tavily-api-key      # Web search (blogs, docs, tutorials)
YOUTUBE_API_KEY=your-youtube-api-key    # YouTube video search
FIRECRAWL_API_KEY=your-firecrawl-key    # Deep content extraction

# Warren's notifications (Twilio SMS)
TWILIO_ACCOUNT_SID=ACxxxxxxxxx          # From Twilio console
TWILIO_AUTH_TOKEN=your-auth-token       # From Twilio console
TWILIO_FROM_NUMBER=+1234567890          # Your Twilio phone number
ALERT_PHONE_NUMBER=+1234567890          # Your phone for alerts
```

### MCP Servers

Configure MCP servers in `agents.py`:

```python
mcp_client = MultiServerMCPClient({
    "parser": {"transport": "http", "url": "http://localhost:8001/mcp"},
    "coder": {"transport": "stdio", "command": "python", "args": ["coder_script.py"]},
    # ... additional servers
})
```

## Development Status

### Completed
- [x] Pydantic data models for all agents
- [x] Architecture diagram (draw.io)
- [x] README documentation

### In Progress
- [ ] Agent node implementations
- [ ] PDR gate with human-in-the-loop
- [ ] Warren supervisor pattern

### Planned
- [ ] MCP server implementations
- [ ] Tool definitions for each agent
- [ ] End-to-end testing
- [ ] Non-functional testing capabilities

## Future Enhancements

- Parallel execution where possible (e.g., Rick in parallel with Tim post-tests)
- Explicit retry loops for failed tests
- Integration with external issue trackers (Jira, Linear)
- Metrics and observability
- Multi-tenant support

## License

[TBD]

## Contributors

- Development Team: Chloe, Matt, Tim, Warren, Paul, Roger, Jon, Rick, Brad
- Architecture: Lily (AI Engineer)
