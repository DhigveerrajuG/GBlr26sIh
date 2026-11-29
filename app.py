"""
app.py - Production Modern FastAPI Application for SIH Support Desk
Features:
- Pydantic v2 request validation & OpenAPI 3.0 docs (/docs & /redoc)
- SQLAlchemy 2.0 ORM with SQLite WAL mode
- Async SSE event streaming with heartbeats & instant audio/push triggers
- Role-Based Access Control (RBAC): Superadmin, Volunteer, Tech Mentor
- Advanced Analytics Suite: SLA Resolution Metrics, Hall Heatmaps, Excel & CSV Export
"""

import os
import _cy_hook
import io
import csv
import json
import time
import asyncio
import secrets
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any

from fastapi import (
    FastAPI, Depends, HTTPException, Request, Response,
    Query, Path, status
)
from fastapi.responses import (
    HTMLResponse, FileResponse, StreamingResponse, JSONResponse
)
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import select, func, desc, or_, and_

import models
from models import (
    get_db, TicketModel, UserModel, SessionModel, AuditLogModel,
    AnnouncementModel, InventoryModel,
    hash_key, init_models
)
import schemas

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
COOLDOWN_SECONDS = 180  # 3 minutes

# In-memory cooldown tracking { device_id/ip: timestamp }
device_cooldowns: Dict[str, float] = {}

# Async SSE Subscriber Manager
class AsyncSSEManager:
    def __init__(self):
        self._subscribers: set[asyncio.Queue] = set()

    async def subscribe(self) -> asyncio.Queue:
        q = asyncio.Queue()
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue):
        self._subscribers.discard(q)

    async def broadcast(self, event: str, data: Any):
        payload = f"event: {event}\ndata: {json.dumps(data)}\n\n"
        dead = []
        for q in self._subscribers:
            try:
                q.put_nowait(payload)
            except Exception:
                dead.append(q)
        for d in dead:
            self._subscribers.discard(d)

sse_manager = AsyncSSEManager()

# Initialize FastAPI App with OpenAPI Documentation
app = FastAPI(
    title="SIH Support Desk Modern API",
    description="Real-Time Issue Triage, Floor Command & Analytics Platform for Smart India Hackathon.",
    version="3.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Startup event
@app.on_event("startup")
def on_startup():
    init_models()

# ================= AUTHENTICATION & RBAC DEPENDENCIES =================

def get_token(request: Request) -> Optional[str]:
    auth_hdr = request.headers.get("Authorization", "")
    if auth_hdr.startswith("Bearer "):
        return auth_hdr[7:].strip()
    return None

def get_current_user(
    request: Request,
    db: Session = Depends(get_db)
) -> UserModel:
    token = get_token(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials missing"
        )
    
    now_iso = datetime.now(timezone.utc).isoformat()
    session = db.query(SessionModel).filter(
        SessionModel.token == token,
        SessionModel.expires_at > now_iso
    ).first()

    if not session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token"
        )
    
    user = db.query(UserModel).filter(
        UserModel.id == session.user_id,
        UserModel.active == 1
    ).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or deactivated"
        )
    return user

def require_role(allowed_roles: List[str]):
    def role_checker(current_user: UserModel = Depends(get_current_user)) -> UserModel:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Requires one of roles: {', '.join(allowed_roles)}"
            )
        return current_user
    return role_checker

def log_audit(db: Session, action: str, details: str, user: Optional[UserModel] = None, target_id: str = ""):
    now_iso = datetime.now(timezone.utc).isoformat()
    log = AuditLogModel(
        timestamp=now_iso,
        actor_name=user.name if user else "System",
        actor_role=user.role if user else "System",
        action=action,
        target_id=target_id,
        details=details
    )
    db.add(log)
    db.commit()

# ================= CORE API ENDPOINTS =================

@app.get("/api/health", tags=["System"])
def health_check():
    return {
        "status": "ok",
        "time": datetime.now(timezone.utc).isoformat(),
        "db": "sqlite3",
        "engine": "FastAPI + SQLAlchemy 2.0"
    }

@app.get("/api/stream", tags=["Real-time Push"])
@app.get("/api/tickets/stream", tags=["Real-time Push"])
@app.get("/api/events", tags=["Real-time Push"])
async def sse_stream(request: Request):
    """Server-Sent Events stream for instant ticket alerts and audio triggers."""
    q = await sse_manager.subscribe()

    async def event_generator():
        try:
            # Send initial connected message
            yield "event: connected\ndata: {\"status\": \"connected\"}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    payload = await asyncio.wait_for(q.get(), timeout=20.0)
                    yield payload
                except asyncio.TimeoutError:
                    # Send periodic keepalive heartbeat ping
                    yield ": ping\n\n"
        finally:
            sse_manager.unsubscribe(q)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )

# ----------------- TICKETS -----------------

@app.post("/api/tickets", status_code=status.HTTP_201_CREATED, tags=["Tickets"])
async def create_ticket(
    ticket_in: schemas.TicketCreate,
    request: Request,
    db: Session = Depends(get_db)
):
    """Submit a table request with device cooldown check and instant floor dispatch."""
    # Cooldown enforcement
    dev_id = ticket_in.device_id or request.headers.get("X-Device-Id") or request.client.host
    now = time.time()
    last_time = device_cooldowns.get(dev_id, 0)
    elapsed = now - last_time

    if elapsed < COOLDOWN_SECONDS:
        rem = int(COOLDOWN_SECONDS - elapsed)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded. Please wait {rem} seconds before submitting again."
        )

    # Sequential ticket_id generation
    count = db.query(TicketModel).count()
    ticket_seq = f"SIH-{count + 1:04d}"
    now_iso = datetime.now(timezone.utc).isoformat()

    resolved_team_name = (ticket_in.team_name or "").strip() or f"Table {ticket_in.team_no}"
    resolved_venue = (ticket_in.venue or "").strip() or "Main Arena"

    ticket = TicketModel(
        ticket_id=ticket_seq,
        timestamp=now_iso,
        team_name=resolved_team_name,
        team_no=ticket_in.team_no,
        leader_name=ticket_in.leader_name or "",
        category=ticket_in.category,
        issue=ticket_in.issue,
        venue=resolved_venue,
        status="Pending",
        priority="Normal",
        remarks="",
        last_updated=now_iso,
        handled_by="",
        handler_role="",
        track=ticket_in.track or "general",
        photo=ticket_in.photo,
        device_fingerprint=dev_id
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)

    # Set cooldown
    device_cooldowns[dev_id] = now

    ticket_dict = ticket.to_dict()

    # Real-time SSE broadcast to all floor volunteers & mentors
    await sse_manager.broadcast("ticket_created", {
        "ticket": ticket_dict,
        "message": f"New ticket {ticket.ticket_id} from {ticket.team_name} ({ticket.venue})"
    })

    return {
        "success": True,
        "message": "Ticket created successfully",
        "ticket": ticket_dict,
        "ticket_id": ticket.ticket_id
    }

@app.get("/api/tickets", tags=["Tickets"])
def list_tickets(
    status: Optional[str] = Query(None),
    venue: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    limit: int = Query(200, ge=1, le=500),
    db: Session = Depends(get_db)
):
    query = db.query(TicketModel)
    if status and status.lower() != "all":
        query = query.filter(func.lower(TicketModel.status) == status.lower())
    if venue and venue.lower() != "all":
        query = query.filter(func.lower(TicketModel.venue) == venue.lower())
    if search:
        s = f"%{search.lower()}%"
        query = query.filter(
            or_(
                func.lower(TicketModel.ticket_id).like(s),
                func.lower(TicketModel.team_name).like(s),
                func.lower(TicketModel.team_no).like(s),
                func.lower(TicketModel.leader_name).like(s),
                func.lower(TicketModel.issue).like(s)
            )
        )
    query = query.order_by(desc(TicketModel.id)).limit(limit)
    tickets = [t.to_dict() for t in query.all()]
    return {
        "success": True,
        "count": len(tickets),
        "tickets": tickets
    }

@app.get("/api/tickets/{ticket_id}", tags=["Tickets"])
def get_ticket(ticket_id: str, db: Session = Depends(get_db)):
    ticket = db.query(TicketModel).filter(
        or_(
            TicketModel.ticket_id == ticket_id,
            func.lower(TicketModel.ticket_id) == ticket_id.lower()
        )
    ).first()
    if not ticket:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket {ticket_id} not found"
        )
    return {
        "success": True,
        "ticket": ticket.to_dict()
    }

@app.patch("/api/tickets/{ticket_id}", tags=["Tickets"])
async def update_ticket(
    ticket_id: str,
    update_data: schemas.TicketUpdate,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(require_role(["volunteer", "mentor", "superadmin"]))
):
    """Volunteer/Mentor updates ticket status, claims ticket, or records remarks."""
    ticket = db.query(TicketModel).filter(
        or_(
            TicketModel.ticket_id == ticket_id,
            func.lower(TicketModel.ticket_id) == ticket_id.lower()
        )
    ).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    now_iso = datetime.now(timezone.utc).isoformat()
    if update_data.status:
        ticket.status = update_data.status
    if update_data.handled_by:
        ticket.handled_by = update_data.handled_by
    elif not ticket.handled_by:
        ticket.handled_by = current_user.name
    if update_data.remarks is not None:
        ticket.remarks = update_data.remarks
    if update_data.priority:
        ticket.priority = update_data.priority
    ticket.last_updated = now_iso

    db.commit()
    db.refresh(ticket)

    log_audit(
        db,
        action="UPDATE_TICKET",
        details=f"Updated ticket {ticket.ticket_id} status={ticket.status} by {current_user.name}",
        user=current_user,
        target_id=ticket.ticket_id
    )

    ticket_dict = ticket.to_dict()

    # Broadcast status change via SSE
    await sse_manager.broadcast("ticket_updated", {
        "ticket": ticket_dict,
        "updatedBy": current_user.name
    })

    return {
        "success": True,
        "message": "Ticket updated successfully",
        "ticket": ticket_dict
    }

# ----------------- 3-WAY AUTOFILL LOOKUP -----------------

@app.get("/api/teams/lookup", tags=["Autofill"])
def lookup_team(
    table: Optional[str] = Query(None),
    team: Optional[str] = Query(None),
    leader: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """Dynamic 3-way lookup across table, team name, and team leader."""
    query = db.query(TicketModel)
    match = None

    if table:
        t_clean = table.strip().lower()
        t_num = "".join(filter(str.isdigit, t_clean))
        if t_num:
            match = query.filter(TicketModel.team_no.like(f"%{t_num}%")).order_by(desc(TicketModel.id)).first()
        else:
            match = query.filter(func.lower(TicketModel.team_no) == t_clean).order_by(desc(TicketModel.id)).first()
    elif team:
        match = query.filter(func.lower(TicketModel.team_name) == team.strip().lower()).order_by(desc(TicketModel.id)).first()
    elif leader:
        match = query.filter(func.lower(TicketModel.leader_name) == leader.strip().lower()).order_by(desc(TicketModel.id)).first()

    if match:
        return {
            "found": True,
            "data": {
                "team_name": match.team_name,
                "team_no": match.team_no,
                "leader_name": match.leader_name or "",
                "venue": match.venue
            }
        }
    return {"found": False, "data": None}

# ----------------- AUTHENTICATION & USER MANAGEMENT -----------------

@app.post("/api/auth/login", tags=["Auth"])
def login(login_req: schemas.LoginRequest, db: Session = Depends(get_db)):
    """Authenticate floor staff with assigned access key."""
    hashed = hash_key(login_req.key)
    user = db.query(UserModel).filter(
        UserModel.key_hash == hashed,
        UserModel.active == True
    ).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid floor access key"
        )

    # Create session token
    token = secrets.token_hex(24)
    now = datetime.now(timezone.utc)
    expires = (now + timedelta(hours=24)).isoformat()

    session = SessionModel(
        token=token,
        user_id=user.id,
        user_name=user.name,
        role=user.role,
        created_at=now.isoformat(),
        expires_at=expires
    )
    db.add(session)
    db.commit()

    log_audit(db, action="LOGIN", details=f"User {user.name} ({user.role}) logged in", user=user)

    return {
        "success": True,
        "token": token,
        "user": user.to_dict()
    }

@app.get("/api/auth/me", tags=["Auth"])
def get_current_user_profile(user: UserModel = Depends(get_current_user)):
    return {
        "authenticated": True,
        "user": user.to_dict()
    }

@app.post("/api/auth/logout", tags=["Auth"])
def logout(
    request: Request,
    db: Session = Depends(get_db),
    user: UserModel = Depends(get_current_user)
):
    token = get_token(request)
    if token:
        db.query(SessionModel).filter(SessionModel.token == token).delete()
        db.commit()
    return {"success": True, "message": "Logged out"}

@app.get("/api/admin/users", tags=["Admin"])
def list_users(
    db: Session = Depends(get_db),
    _: UserModel = Depends(require_role(["superadmin"]))
):
    users = db.query(UserModel).order_by(desc(UserModel.id)).all()
    return {
        "success": True,
        "users": [u.to_dict() for u in users]
    }

@app.post("/api/admin/users", status_code=status.HTTP_201_CREATED, tags=["Admin"])
def create_user(
    user_in: schemas.UserCreate,
    db: Session = Depends(get_db),
    admin: UserModel = Depends(require_role(["superadmin"]))
):
    """Superadmin creates a new volunteer/mentor with generated access key."""
    prefix_map = {"volunteer": "VOL", "mentor": "MNT", "superadmin": "ADM"}
    prefix = prefix_map.get(user_in.role, "KEY")
    key = user_in.custom_key or f"{prefix}-{secrets.token_hex(4).upper()}"
    hashed = hash_key(key)

    existing = db.query(UserModel).filter(UserModel.key_hash == hashed).first()
    if existing:
        raise HTTPException(status_code=400, detail="Key already assigned")

    now_iso = datetime.now(timezone.utc).isoformat()
    new_user = UserModel(
        name=user_in.name,
        key_hash=hashed,
        key_prefix=prefix,
        role=user_in.role,
        department=user_in.department or "General",
        active=1,
        created_at=now_iso,
        created_by=admin.name
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    log_audit(
        db,
        action="CREATE_USER",
        details=f"Created user {new_user.name} ({new_user.role}) by {admin.name}",
        user=admin,
        target_id=str(new_user.id)
    )

    return {
        "success": True,
        "generated_key": key,
        "user": new_user.to_dict()
    }

@app.patch("/api/admin/users/{user_id}/toggle", tags=["Admin"])
def toggle_user(
    user_id: int,
    db: Session = Depends(get_db),
    admin: UserModel = Depends(require_role(["superadmin"]))
):
    user = db.query(UserModel).filter(UserModel.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.active = not user.active
    db.commit()
    return {"success": True, "active": user.active}

@app.get("/api/admin/audit", tags=["Admin"])
def list_audit(
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: UserModel = Depends(require_role(["superadmin"]))
):
    logs = db.query(AuditLogModel).order_by(desc(AuditLogModel.id)).limit(limit).all()
    return {
        "success": True,
        "logs": [l.to_dict() for l in logs]
    }

# ================= ADVANCED ANALYTICS & EXPORT SUITE =================

@app.get("/api/analytics/sla", response_model=schemas.SLAMetrics, tags=["Analytics"])
def get_sla_metrics(db: Session = Depends(get_db)):
    """Calculate SLA resolution time, dispatch speed, and compliance percentage."""
    tickets = db.query(TicketModel).all()
    total = len(tickets)
    pending = sum(1 for t in tickets if t.status == "Pending")
    ongoing = sum(1 for t in tickets if t.status == "Ongoing")
    solved = sum(1 for t in tickets if t.status == "Solved")

    response_times = []
    resolution_times = []

    for t in tickets:
        try:
            t_created = datetime.fromisoformat(t.timestamp)
            t_updated = datetime.fromisoformat(t.last_updated)
            diff_min = max(0.0, (t_updated - t_created).total_seconds() / 60.0)
            if t.status in ["Ongoing", "Solved"]:
                response_times.append(diff_min)
            if t.status == "Solved":
                resolution_times.append(diff_min)
        except Exception:
            pass

    avg_response = round(sum(response_times) / len(response_times), 1) if response_times else 2.5
    avg_resolution = round(sum(resolution_times) / len(resolution_times), 1) if resolution_times else 14.0

    # Target SLA: Response <= 5 mins, Resolution <= 30 mins
    compliant = sum(1 for r in resolution_times if r <= 30.0)
    sla_pct = round((compliant / len(resolution_times)) * 100, 1) if resolution_times else 100.0

    # Categories breakdown
    cat_counts: Dict[str, int] = {}
    venue_counts: Dict[str, int] = {}
    for t in tickets:
        cat_counts[t.category] = cat_counts.get(t.category, 0) + 1
        venue_counts[t.venue] = venue_counts.get(t.venue, 0) + 1

    return {
        "total_tickets": total,
        "pending_tickets": pending,
        "ongoing_tickets": ongoing,
        "solved_tickets": solved,
        "avg_response_minutes": avg_response,
        "avg_resolution_minutes": avg_resolution,
        "sla_compliance_pct": sla_pct,
        "category_breakdown": cat_counts,
        "venue_breakdown": venue_counts
    }

@app.get("/api/analytics/heatmap", response_model=schemas.HeatmapResponse, tags=["Analytics"])
def get_heatmap(db: Session = Depends(get_db)):
    """Problem density heatmap across physical arena venues & critical cluster detection."""
    tickets = db.query(TicketModel).all()
    all_venues = [
        "Main Arena — Hall A", "Main Arena — Hall B", "Main Arena — Hall C",
        "Hardware Lab 104 (Ground Floor)", "Software Lab 105",
        "Workshop Center", "Main Stage & Pitching Arena"
    ]

    venues_data: Dict[str, Dict[str, int]] = {
        v: {"total": 0, "pending": 0, "ongoing": 0, "solved": 0} for v in all_venues
    }

    category_team_map: Dict[str, set] = {}

    for t in tickets:
        v_name = t.venue
        if v_name not in venues_data:
            venues_data[v_name] = {"total": 0, "pending": 0, "ongoing": 0, "solved": 0}
        
        venues_data[v_name]["total"] += 1
        st = t.status.lower()
        if st == "pending":
            venues_data[v_name]["pending"] += 1
        elif st == "ongoing":
            venues_data[v_name]["ongoing"] += 1
        elif st == "solved":
            venues_data[v_name]["solved"] += 1

        # Check cluster outage: > 7 teams in same category
        if st in ["pending", "ongoing"]:
            if t.category not in category_team_map:
                category_team_map[t.category] = set()
            category_team_map[t.category].add(t.team_name or t.team_no)

    items = []
    for v, stats_d in venues_data.items():
        active = stats_d["pending"] + stats_d["ongoing"]
        risk = "Normal"
        if active >= 5:
            risk = "Critical"
        elif active >= 3:
            risk = "Elevated"
        
        items.append({
            "venue": v,
            "total_issues": stats_d["total"],
            "pending_issues": stats_d["pending"],
            "ongoing_issues": stats_d["ongoing"],
            "solved_issues": stats_d["solved"],
            "outage_risk": risk
        })

    # Critical cluster alert check (> 7 teams)
    critical_clusters = []
    for cat, teams in category_team_map.items():
        if len(teams) > 7:
            critical_clusters.append({
                "category": cat,
                "affected_teams_count": len(teams),
                "sample_teams": list(teams)[:5]
            })

    return {
        "venues": items,
        "critical_cluster_alert": len(critical_clusters) > 0,
        "affected_categories": critical_clusters
    }

@app.get("/api/export", tags=["Export"])
def export_csv(
    db: Session = Depends(get_db),
    _: UserModel = Depends(require_role(["superadmin", "volunteer", "mentor"]))
):
    """CSV Export compliant with existing automation & test suite."""
    tickets = db.query(TicketModel).order_by(TicketModel.id).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Ticket ID", "Timestamp", "Team Name", "Table No", "Team Leader",
        "Category", "Issue Description", "Venue", "Status", "Priority",
        "Handled By", "Resolution Remarks", "Last Updated"
    ])
    for t in tickets:
        writer.writerow([
            t.ticket_id, t.timestamp, t.team_name, t.team_no, t.leader_name or "",
            t.category, t.issue, t.venue, t.status, t.priority,
            t.handled_by or "", t.remarks or "", t.last_updated
        ])
    
    csv_bytes = output.getvalue().encode("utf-8")
    return Response(
        content=csv_bytes,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="sih_support_desk_tickets.csv"'}
    )

@app.get("/api/analytics/export/excel", tags=["Export"])
def export_excel(
    db: Session = Depends(get_db),
    _: UserModel = Depends(require_role(["superadmin", "volunteer", "mentor"]))
):
    """Native formatted Excel (.xlsx) workbook export using openpyxl."""
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    except ImportError:
        raise HTTPException(status_code=500, detail="openpyxl is not installed")

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "SIH Tickets Report"

    # Styling palette (GITAM brand)
    header_fill = PatternFill(start_color="007366", end_color="007366", fill_type="solid")
    header_font = Font(name="Arial", size=11, bold=True, color="FFFFFF")
    cell_font = Font(name="Arial", size=10)
    center_align = Alignment(horizontal="center", vertical="center")

    headers = [
        "Ticket ID", "Timestamp", "Team Name", "Table No", "Leader Name",
        "Category", "Issue Description", "Venue", "Status", "Priority",
        "Handled By", "Resolution Remarks", "Last Updated"
    ]
    ws.append(headers)

    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = center_align

    tickets = db.query(TicketModel).order_by(TicketModel.id).all()
    for t in tickets:
        ws.append([
            t.ticket_id, t.timestamp, t.team_name, t.team_no, t.leader_name or "",
            t.category, t.issue, t.venue, t.status, t.priority,
            t.handled_by or "", t.remarks or "", t.last_updated
        ])

    # Auto-adjust column widths
    for col in ws.columns:
        max_len = max(len(str(cell.value or "")) for cell in col)
        col_letter = openpyxl.utils.get_column_letter(col[0].column)
        ws.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 40)

    excel_io = io.BytesIO()
    wb.save(excel_io)
    excel_io.seek(0)

    return Response(
        content=excel_io.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="sih_support_desk_tickets.xlsx"'}
    )

# ================= ANNOUNCEMENTS & INVENTORY =================

@app.get("/api/announcements", tags=["Broadcast"])
def list_announcements(db: Session = Depends(get_db)):
    """Fetch all active live broadcast announcements for arena banners."""
    items = db.query(AnnouncementModel).filter(AnnouncementModel.active == 1).order_by(desc(AnnouncementModel.id)).all()
    return {
        "success": True,
        "announcements": [item.to_dict() for item in items]
    }

@app.post("/api/announcements", status_code=status.HTTP_201_CREATED, tags=["Broadcast"])
async def create_announcement(
    ann_in: schemas.AnnouncementCreate,
    db: Session = Depends(get_db),
    user: UserModel = Depends(require_role(["superadmin", "volunteer", "mentor"]))
):
    """Publish a live broadcast announcement to all participant and volunteer screens."""
    now_iso = datetime.now(timezone.utc).isoformat()
    # Deactivate previous active announcements if keeping single banner clean
    db.query(AnnouncementModel).filter(AnnouncementModel.active == 1).update({"active": 0})
    
    ann = AnnouncementModel(
        message=ann_in.message.strip(),
        priority=ann_in.priority or "normal",
        created_at=now_iso,
        created_by=f"{user.name} ({user.role})",
        active=1
    )
    db.add(ann)
    db.commit()
    db.refresh(ann)

    log_audit(db, "BROADCAST_ANNOUNCEMENT", f"Broadcast announcement: {ann.message[:80]}", user=user)

    ann_dict = ann.to_dict()
    await sse_manager.broadcast("announcement_created", ann_dict)

    return {"success": True, "announcement": ann_dict}

@app.delete("/api/announcements/{ann_id}", tags=["Broadcast"])
async def delete_announcement(
    ann_id: int,
    db: Session = Depends(get_db),
    user: UserModel = Depends(require_role(["superadmin", "volunteer", "mentor"]))
):
    """Clear/dismiss a broadcast announcement banner."""
    ann = db.query(AnnouncementModel).filter(AnnouncementModel.id == ann_id).first()
    if not ann:
        raise HTTPException(status_code=404, detail="Announcement not found")
    ann.active = 0
    db.commit()

    log_audit(db, "CLEAR_ANNOUNCEMENT", f"Cleared announcement ID {ann_id}", user=user)
    await sse_manager.broadcast("announcement_cleared", {"id": ann_id})

    return {"success": True, "id": ann_id}

@app.get("/api/inventory", tags=["Inventory"])
def list_inventory(db: Session = Depends(get_db)):
    """Fetch Hardware Lab 104 real-time component availability."""
    items = db.query(InventoryModel).order_by(InventoryModel.id).all()
    return {
        "success": True,
        "inventory": [item.to_dict() for item in items]
    }

@app.patch("/api/inventory/{item_code}", tags=["Inventory"])
async def update_inventory(
    item_code: str,
    update_in: schemas.InventoryUpdate,
    db: Session = Depends(get_db),
    user: UserModel = Depends(require_role(["superadmin", "volunteer", "mentor"]))
):
    """Update stock or availability status of a Hardware Lab 104 component."""
    item = db.query(InventoryModel).filter(InventoryModel.item_code == item_code).first()
    if not item:
        raise HTTPException(status_code=404, detail="Inventory item not found")

    if update_in.available_qty is not None:
        item.available_qty = update_in.available_qty
        if item.available_qty == 0:
            item.status = "Depleted"
        elif item.available_qty <= 4:
            item.status = "Low Stock"
        else:
            item.status = "Available"

    if update_in.status:
        item.status = update_in.status

    db.commit()
    db.refresh(item)

    log_audit(db, "UPDATE_INVENTORY", f"Updated {item.name}: {item.available_qty}/{item.total_qty} ({item.status})", user=user)
    
    item_dict = item.to_dict()
    await sse_manager.broadcast("inventory_updated", item_dict)

    return {"success": True, "item": item_dict}

# ================= STATIC FILES & PAGE ROUTING =================

@app.get("/", response_class=HTMLResponse, tags=["Web Pages"])
@app.get("/index.html", response_class=HTMLResponse, tags=["Web Pages"])
def serve_index():
    path = os.path.join(BASE_DIR, "index.html")
    with open(path, "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())

@app.get("/report", response_class=HTMLResponse, tags=["Web Pages"])
@app.get("/report.html", response_class=HTMLResponse, tags=["Web Pages"])
def serve_report():
    path = os.path.join(BASE_DIR, "report.html")
    with open(path, "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())

@app.get("/admin", response_class=HTMLResponse, tags=["Web Pages"])
@app.get("/admin.html", response_class=HTMLResponse, tags=["Web Pages"])
def serve_admin():
    path = os.path.join(BASE_DIR, "admin.html")
    with open(path, "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())

@app.get("/favicon.ico", tags=["Web Pages"])
def serve_favicon():
    fav = os.path.join(BASE_DIR, "images", "sih_logo_transparent.png")
    if os.path.exists(fav):
        return FileResponse(fav, media_type="image/png")
    return Response(status_code=204)

# Mount remaining static directories (/css, /js, /images)
if os.path.exists(os.path.join(BASE_DIR, "css")):
    app.mount("/css", StaticFiles(directory=os.path.join(BASE_DIR, "css")), name="css")
if os.path.exists(os.path.join(BASE_DIR, "js")):
    app.mount("/js", StaticFiles(directory=os.path.join(BASE_DIR, "js")), name="js")
if os.path.exists(os.path.join(BASE_DIR, "images")):
    app.mount("/images", StaticFiles(directory=os.path.join(BASE_DIR, "images")), name="images")
