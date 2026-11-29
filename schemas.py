"""
schemas.py - Pydantic v2 Models for SIH Support Desk Modernization
Provides request validation, response serialization, and OpenAPI specs.
"""

from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List, Dict, Any

class TicketCreate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    team_no: str = Field(..., alias="teamNo", min_length=1, max_length=50)
    team_name: Optional[str] = Field(default="", alias="teamName", max_length=100)
    leader_name: Optional[str] = Field(default="", alias="leaderName", max_length=100)
    category: str = Field(..., min_length=1, max_length=100)
    issue: str = Field(..., min_length=1, max_length=2000)
    venue: Optional[str] = Field(default="Main Arena", max_length=100)
    track: Optional[str] = Field(default="general", max_length=50)
    photo: Optional[str] = Field(default=None, description="Base64 data URL of attached photo/screenshot")
    device_id: Optional[str] = Field(default=None, alias="deviceId", max_length=100)

class TicketUpdate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    status: Optional[str] = Field(default=None, pattern="^(Pending|Ongoing|Solved|Escalated)$")
    handled_by: Optional[str] = Field(default=None, alias="handledBy", max_length=100)
    remarks: Optional[str] = Field(default=None, max_length=1000)
    priority: Optional[str] = Field(default=None, pattern="^(Low|Normal|High|Critical)$")

class TicketResponse(BaseModel):
    id: int
    ticket_id: str
    timestamp: str
    team_name: str
    team_no: str
    leader_name: Optional[str] = ""
    category: str
    issue: str
    venue: str
    status: str
    priority: str
    remarks: Optional[str] = ""
    last_updated: str
    handled_by: Optional[str] = ""
    track: Optional[str] = "general"
    photo: Optional[str] = None

class LoginRequest(BaseModel):
    key: str = Field(..., min_length=1, max_length=100)

class UserCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    role: str = Field(..., pattern="^(volunteer|mentor|superadmin)$")
    department: Optional[str] = Field(default="General", max_length=100)
    custom_key: Optional[str] = Field(default=None, alias="key", max_length=100)

class UserResponse(BaseModel):
    id: int
    name: str
    role: str
    department: Optional[str] = "General"
    active: bool
    created_at: str

class SLAMetrics(BaseModel):
    total_tickets: int
    pending_tickets: int
    ongoing_tickets: int
    solved_tickets: int
    avg_response_minutes: float
    avg_resolution_minutes: float
    sla_compliance_pct: float
    category_breakdown: Dict[str, int]
    venue_breakdown: Dict[str, int]

class AnnouncementCreate(BaseModel):
    message: str = Field(..., min_length=1, max_length=1000)
    priority: Optional[str] = Field(default="normal", pattern="^(info|normal|urgent)$")

class InventoryUpdate(BaseModel):
    available_qty: Optional[int] = Field(default=None, ge=0)
    status: Optional[str] = Field(default=None)

class HeatmapVenueItem(BaseModel):
    venue: str
    total_issues: int
    pending_issues: int
    ongoing_issues: int
    solved_issues: int
    outage_risk: str  # Normal, Elevated, Critical

class HeatmapResponse(BaseModel):
    venues: List[HeatmapVenueItem]
    critical_cluster_alert: bool
    affected_categories: List[Dict[str, Any]]
