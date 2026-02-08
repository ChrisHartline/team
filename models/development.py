"""
Development Models - Paul, Roger, Jon Outputs

These models capture code, code review, and testing outputs.
"""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field

from models.enums import Priority


class CodeReviewFinding(BaseModel):
    """Individual finding from code review."""
    id: str
    file_path: str
    line_number: Optional[int] = None
    severity: Priority
    category: str = Field(..., description="e.g., style, bug, security, performance")
    description: str
    suggestion: Optional[str] = None
    resolved: bool = False


class CodeReviewResult(BaseModel):
    """
    ROGER's output: Code review results.
    """
    reviewed_files: List[str] = Field(default_factory=list)
    findings: List[CodeReviewFinding] = Field(default_factory=list)
    
    # Counts
    critical_count: int = 0
    high_count: int = 0
    medium_count: int = 0
    low_count: int = 0
    
    # Decision
    approved: bool = False
    comments: str = ""
    
    reviewed_at: datetime = Field(default_factory=datetime.now)
    reviewer: str = "Roger"


class TestCase(BaseModel):
    """Individual test case result."""
    id: str
    name: str
    description: Optional[str] = None
    related_requirement: Optional[str] = None
    status: str = Field(..., description="passed, failed, skipped, error")
    duration_ms: Optional[int] = None
    error_message: Optional[str] = None


class TestResults(BaseModel):
    """
    JON's output: Test execution results.
    """
    test_suite: str
    test_cases: List[TestCase] = Field(default_factory=list)
    
    # Summary
    total: int = 0
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    errors: int = 0
    
    # Coverage
    coverage_percent: Optional[float] = None
    
    # Decision
    all_passed: bool = False
    can_proceed: bool = False
    
    executed_at: datetime = Field(default_factory=datetime.now)
    tester: str = "Jon"
