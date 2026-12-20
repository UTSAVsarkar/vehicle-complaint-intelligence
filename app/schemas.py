from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class IssueType(str, Enum):
    MECHANICAL = "Mechanical"
    ELECTRICAL = "Electrical"
    SERVICE = "Service"


class Severity(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"


class ComplaintIn(BaseModel):
    complaint_text: str = Field(..., min_length=10, max_length=4000)
    customer_name: Optional[str] = None
    vehicle: Optional[str] = None
    contact_email: Optional[str] = None


class LLMAnalysis(BaseModel):
    """Structure the LLM is forced to return (validated by LangChain's parser)."""

    issue_type: IssueType = Field(description="Mechanical, Electrical or Service")
    severity: Severity = Field(description="Low, Medium or High")
    affected_component: str = Field(description="Main vehicle part or process involved, e.g. 'brakes'")
    summary: str = Field(description="One-sentence neutral summary of the complaint")
    safety_critical: bool = Field(description="True if the issue can endanger occupants or others")
    recommended_action: str = Field(description="Next step for the service team, one sentence")


class ComplaintOut(LLMAnalysis):
    complaint_id: str
    customer_name: Optional[str] = None
    vehicle: Optional[str] = None
    contact_email: Optional[str] = None
    complaint_text: str
    escalate: bool
    source: str  # "llm" or "rules-fallback"
    latency_ms: int
    created_at: str
    logged_to_sheets: bool = False
    escalation_email_sent: bool = False
