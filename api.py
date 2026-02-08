"""
FastAPI Backend for Multi-Agent Development Team
Provides chat interface to Chloe and workflow status updates.
"""

import asyncio
import json
import os
from datetime import datetime
from typing import Optional, List, Dict, Any
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

# Import our agents (we'll use a simplified version for the API)
from agents import (
    run_agents,
    WorkflowState,
)


# =============================================================================
# PYDANTIC MODELS FOR API
# =============================================================================

class ChatMessage(BaseModel):
    role: str  # "user" or "assistant"
    content: str
    timestamp: Optional[str] = None


class ProjectRequest(BaseModel):
    """Initial project request from user."""
    description: str
    name: Optional[str] = None
    constraints: Optional[List[str]] = None
    integrations: Optional[List[str]] = None


class AgentStatusResponse(BaseModel):
    """Status of an agent in the workflow."""
    name: str
    status: str  # "idle", "working", "complete", "error"
    message: Optional[str] = None


class WorkflowStatusResponse(BaseModel):
    """Overall workflow status."""
    phase: str
    agents: List[AgentStatusResponse]
    pdr_approved: bool
    error: Optional[str] = None


class ChatResponse(BaseModel):
    """Response from Chloe."""
    message: str
    requirements_complete: bool
    clarifying_questions: List[str]
    extracted_requirements: Optional[Dict[str, Any]] = None


# =============================================================================
# IN-MEMORY STATE (would use Redis/DB in production)
# =============================================================================

sessions: Dict[str, Dict[str, Any]] = {}


# =============================================================================
# FASTAPI APP
# =============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    print("[API] Starting Multi-Agent API...")
    yield
    print("[API] Shutting down Multi-Agent API...")


app = FastAPI(
    title="Multi-Agent Development Team API",
    description="Chat with Chloe to define requirements and run the full development workflow.",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173", "http://localhost:5177", "http://localhost:5178", "http://127.0.0.1:5178"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =============================================================================
# ENDPOINTS
# =============================================================================

@app.get("/")
async def root():
    """Health check."""
    return {"status": "ok", "message": "Multi-Agent Development Team API"}


@app.post("/api/sessions")
async def create_session():
    """Create a new chat session."""
    import uuid
    session_id = str(uuid.uuid4())
    sessions[session_id] = {
        "messages": [],
        "state": None,
        "phase": "gathering",
        "requirements": None,
    }
    return {"session_id": session_id}


@app.get("/api/sessions/{session_id}")
async def get_session(session_id: str):
    """Get session state."""
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    return sessions[session_id]


@app.post("/api/sessions/{session_id}/chat")
async def chat_with_chloe(session_id: str, request: ProjectRequest):
    """
    Chat with Chloe to gather requirements.
    Returns Chloe's response and any clarifying questions.
    """
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = sessions[session_id]
    
    # Add user message
    session["messages"].append({
        "role": "user",
        "content": request.description,
        "timestamp": datetime.now().isoformat(),
    })
    
    # Build context from conversation
    conversation = "\n".join([
        f"{m['role'].upper()}: {m['content']}" 
        for m in session["messages"]
    ])
    
    # Use LLM to have Chloe respond
    from langchain_anthropic import ChatAnthropic
    from langchain_core.prompts import ChatPromptTemplate
    
    llm = ChatAnthropic(
        model="claude-sonnet-4-20250514",
        api_key=os.getenv("CLAUDE_API_KEY") or os.getenv("ANTHROPIC_API_KEY"),
    )
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are Chloe, a friendly Requirements Analyst AI.

Your job is to gather project requirements through conversation. Be warm and professional.

Guidelines:
1. Ask clarifying questions to understand the project fully
2. Identify functional and non-functional requirements
3. Understand constraints (technology, budget, timeline)
4. Identify integration points with other systems
5. When you have enough info, summarize the requirements

Respond in JSON format:
{{
    "message": "Your conversational response to the user",
    "clarifying_questions": ["question1", "question2"],
    "requirements_complete": false,
    "extracted_requirements": null
}}

When requirements are complete, set requirements_complete to true and include extracted_requirements with:
{{
    "project_name": "...",
    "project_description": "...",
    "requirements": [...],
    "constraints": {{...}},
    "integrations": [...]
}}"""),
        ("human", f"""Conversation so far:
{conversation}

Respond as Chloe. If you have enough information to proceed, set requirements_complete to true."""),
    ])
    
    try:
        messages = prompt.format_messages()
        response = await llm.ainvoke(messages)
        
        # Parse response
        content = response.content
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0]
        elif "```" in content:
            content = content.split("```")[1].split("```")[0]
        
        result = json.loads(content)
        
        # Add Chloe's response to session
        session["messages"].append({
            "role": "assistant",
            "content": result["message"],
            "timestamp": datetime.now().isoformat(),
        })
        
        # Store requirements if complete
        if result.get("requirements_complete") and result.get("extracted_requirements"):
            session["requirements"] = result["extracted_requirements"]
            session["phase"] = "ready"
        
        return ChatResponse(
            message=result["message"],
            requirements_complete=result.get("requirements_complete", False),
            clarifying_questions=result.get("clarifying_questions", []),
            extracted_requirements=result.get("extracted_requirements"),
        )
        
    except Exception as e:
        # Fallback response
        fallback_message = f"I'd love to help you with your project! Could you tell me more about what you're trying to build? What problem are you solving?"
        session["messages"].append({
            "role": "assistant", 
            "content": fallback_message,
            "timestamp": datetime.now().isoformat(),
        })
        return ChatResponse(
            message=fallback_message,
            requirements_complete=False,
            clarifying_questions=[
                "What is the main goal of this project?",
                "Who are the target users?",
                "Are there any specific technologies you need to use?",
            ],
            extracted_requirements=None,
        )


@app.post("/api/sessions/{session_id}/run")
async def run_workflow(session_id: str):
    """
    Run the full development workflow after requirements are gathered.
    Returns a streaming response with agent updates.
    """
    import sys
    
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = sessions[session_id]
    
    if not session.get("requirements"):
        raise HTTPException(status_code=400, detail="Requirements not yet gathered. Continue chatting with Chloe.")
    
    async def generate():
        """Stream workflow updates."""
        session["phase"] = "running"
        
        # Log to console
        print(f"[WORKFLOW] Starting workflow for session {session_id}", flush=True)
        print(f"[WORKFLOW] Requirements: {session['requirements'].get('project_name', 'Unknown')}", flush=True)
        
        # Create initial state - use raw_input as expected by agents.py
        initial_state = {
            "raw_input": json.dumps(session["requirements"]),
            "current_phase": "pre_pdr",
            "current_agent": None,
        }
        
        try:
            # Send start event
            yield f"data: {json.dumps({'type': 'start', 'message': 'Starting workflow...'})}\n\n"
            print(f"[WORKFLOW] Calling run_agents...", flush=True)
            
            # Run the workflow
            final_state = await run_agents(initial_state)
            
            print(f"[WORKFLOW] run_agents completed!", flush=True)
            print(f"[WORKFLOW] Final phase: {final_state.get('current_phase', 'unknown')}", flush=True)
            
            session["state"] = final_state
            session["phase"] = "complete"
            
            # Send complete event
            yield f"data: {json.dumps({'type': 'complete', 'message': 'Workflow complete!'})}\n\n"
            print(f"[WORKFLOW] Session {session_id} complete", flush=True)
            
        except Exception as e:
            import traceback
            session["phase"] = "error"
            error_msg = str(e)
            print(f"[WORKFLOW ERROR] {error_msg}", flush=True)
            print(f"[WORKFLOW ERROR] Traceback:\n{traceback.format_exc()}", flush=True)
            yield f"data: {json.dumps({'type': 'error', 'message': error_msg})}\n\n"
    
    return StreamingResponse(generate(), media_type="text/event-stream")


@app.get("/api/sessions/{session_id}/artifacts")
async def get_artifacts(session_id: str):
    """Get generated artifacts from completed workflow."""
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = sessions[session_id]
    
    if session["phase"] != "complete":
        raise HTTPException(status_code=400, detail="Workflow not yet complete")
    
    state = session.get("state", {})
    
    return {
        "code_artifacts": state.get("code_artifacts", {}),
        "documentation": state.get("documentation", {}),
        "requirements": state.get("requirements", {}),
        "architecture": state.get("architecture", {}),
    }


# =============================================================================
# RUN
# =============================================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
