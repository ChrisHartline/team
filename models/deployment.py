"""
Deployment Models - Brad's Infrastructure Outputs

These models capture deployment configuration and results from Brad.
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class DeploymentSpec(BaseModel):
    """
    BRAD's output: Deployment specification and results.
    """
    # Target
    deployment_target: str = Field(..., description="docker, gcp_cloud_run, gcp_gke, etc.")
    environment: str = Field("development", description="development, staging, production")
    
    # Configuration
    dockerfile_path: Optional[str] = None
    docker_compose_path: Optional[str] = None
    kubernetes_manifests: List[str] = Field(default_factory=list)
    gcp_config: Optional[Dict[str, Any]] = None
    
    # Resources
    cpu_limit: Optional[str] = None
    memory_limit: Optional[str] = None
    replicas: int = 1
    
    # Result
    deployed: bool = False
    deployment_url: Optional[str] = None
    deployment_logs: Optional[str] = None
    
    deployed_at: Optional[datetime] = None
    deployer: str = "Brad"
