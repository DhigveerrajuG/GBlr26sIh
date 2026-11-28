# SIH Support Desk

Real-time floor issue-resolution platform for Smart India Hackathon (SIH).

Venture Development Centre, GITAM University Bengaluru.

---

## Overview

A modernized, high-performance floor support platform designed for high-density hackathons. Participants submit table issues with photo evidence and track resolution status in real time. Floor volunteers and organizers triage, claim, and resolve tickets from an authenticated mobile command console.

### Key Capabilities
- **GITAM Brand Theme**: Visual identity built on the official **GITAM University logo & brand guidelines** (Primary GITAM Green `#007366` and Antique Beige `#F4E4C9` with clean, accessible surfaces).
- **Participant Portal (`index.html`, `report.html`)**:
  - Instant ticket reporting with optional photo/screenshot attachment.
  - 3-way autofill across Table Number, Team Name, and Team Leader.
  - Live ticket status tracking and cooldown rate-limiting.
- **Organizer Command Center (`admin.html`)**:
  - Real-time SLA resolution metrics (Average response speed, average resolution time, SLA compliance %).
  - Live ticket queue with real-time SSE push updates, synthesized audio chimes, and browser push notifications.
  - 1-tap ticket claim and resolution with preset remarks.
  - Role-based access control (Superadmin, Volunteer, Tech Mentor).
  - Hall problem heatmap and critical cluster outage alerts (>7 teams reporting similar issues).
  - Analytics & Export Suite: Native Excel (`.xlsx`) and CSV export.
- **Modern Backend Architecture**:
  - Built with **FastAPI**, **Pydantic v2**, and **SQLAlchemy 2.0** on **Uvicorn**.
  - Interactive OpenAPI 3.0 documentation at `/docs` and `/redoc`.
  - High-concurrency SQLite with WAL mode, foreign keys, and busy timeout protection.

---

## Quick Start

### 1. Run the Server
```bash
python server.py
```

### 2. Access Portals
- **Participant Portal**: [http://localhost:8000](http://localhost:8000)
- **Report Issue**: [http://localhost:8000/report.html](http://localhost:8000/report.html)
- **Command Center**: [http://localhost:8000/admin.html](http://localhost:8000/admin.html)
- **Interactive API Docs (Swagger UI)**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **API Docs (ReDoc)**: [http://localhost:8000/redoc](http://localhost:8000/redoc)
- **Health Check**: [http://localhost:8000/api/health](http://localhost:8000/api/health)

### 3. Run Verification Tests
```bash
python test_system.py
```

---

## Default Access Keys

| Role | Access Key | Permissions |
| :--- | :--- | :--- |
| **Superadmin (Lead Organizer)** | `SIH-OWNER-2026` | Full access, roster management, Excel/CSV export, SLA analytics, audit trail |
| **Floor Volunteer** | `VOL-ALEX-2026` | Claim tickets, update status, add resolution notes, push notifications |
| **Tech Mentor** | `MNT-RAMESH-2026` | Claim tickets, resolve technical and hardware issues |

---

## License

Restrictive Proprietary License. Copyright &copy; 2026. Venture Development Centre, GITAM University Bengaluru. All Rights Reserved. See [LICENSE](LICENSE) for details.
