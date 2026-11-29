"""
models.py - SQLAlchemy 2.0 Models matching exact SQLite schema
"""

import os
import _cy_hook
import hashlib
from datetime import datetime, timezone
from sqlalchemy import (
    create_engine, Column, Integer, String, Text, event
)
from sqlalchemy.orm import declarative_base, sessionmaker, Session

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, 'support_desk.db')
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    DATABASE_URL,
    connect_args={"timeout": 15.0, "check_same_thread": False},
    echo=False
)

@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def hash_key(key: str) -> str:
    """Hash an access key using SHA-256."""
    return hashlib.sha256(key.strip().encode('utf-8')).hexdigest()

class TicketModel(Base):
    __tablename__ = "tickets"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ticket_id = Column(String(50), unique=True, nullable=False, index=True)
    timestamp = Column(String(50), nullable=False)
    team_name = Column(String(100), nullable=False, index=True)
    team_no = Column(String(50), nullable=False, index=True)
    category = Column(String(100), nullable=False, index=True)
    issue = Column(Text, nullable=False)
    venue = Column(String(100), nullable=False, index=True)
    status = Column(String(20), default="Pending", nullable=False, index=True)
    priority = Column(String(20), default="Normal", nullable=False)
    remarks = Column(Text, default="")
    last_updated = Column(String(50), nullable=False)
    handled_by = Column(String(100), default="")
    handler_role = Column(String(50), default="")
    device_fingerprint = Column(String(100), default="")
    track = Column(String(50), default="general")
    leader_name = Column(String(100), default="", nullable=True, index=True)
    photo = Column(Text, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "ticket_id": self.ticket_id,
            "timestamp": self.timestamp,
            "team_name": self.team_name,
            "team_no": self.team_no,
            "leader_name": self.leader_name or "",
            "category": self.category,
            "issue": self.issue,
            "venue": self.venue,
            "status": self.status,
            "priority": self.priority,
            "remarks": self.remarks or "",
            "last_updated": self.last_updated,
            "handled_by": self.handled_by or "",
            "handler_role": self.handler_role or "",
            "track": self.track or "general",
            "photo": self.photo
        }

class UserModel(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    key_hash = Column(String(64), unique=True, nullable=False, index=True)
    key_prefix = Column(String(20), default="")
    role = Column(String(20), nullable=False, index=True)
    active = Column(Integer, default=1, nullable=False)
    department = Column(String(100), default="General")
    created_by = Column(String(100), default="System")
    created_at = Column(String(50), nullable=False)
    last_login = Column(String(50), nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "role": self.role,
            "department": self.department or "General",
            "active": bool(self.active),
            "created_at": self.created_at,
            "created_by": self.created_by or "System"
        }

class SessionModel(Base):
    __tablename__ = "sessions"

    token = Column(String(64), primary_key=True, index=True)
    user_id = Column(Integer, nullable=False)
    user_name = Column(String(100), default="")
    role = Column(String(20), default="")
    created_at = Column(String(50), nullable=False)
    expires_at = Column(String(50), nullable=False)

class AuditLogModel(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(String(50), nullable=False, index=True)
    actor_name = Column(String(100), default="System")
    actor_role = Column(String(50), default="System")
    action = Column(String(100), nullable=False)
    target_id = Column(String(50), default="")
    details = Column(Text, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "timestamp": self.timestamp,
            "actor_name": self.actor_name,
            "actor_role": self.actor_role,
            "action": self.action,
            "target_id": self.target_id,
            "details": self.details
        }

class AnnouncementModel(Base):
    __tablename__ = "announcements"

    id = Column(Integer, primary_key=True, autoincrement=True)
    message = Column(Text, nullable=False)
    priority = Column(String(20), default="normal")  # info, normal, urgent
    created_at = Column(String(50), nullable=False)
    created_by = Column(String(100), default="Lead Organizer")
    active = Column(Integer, default=1)

    def to_dict(self):
        return {
            "id": self.id,
            "message": self.message,
            "priority": self.priority,
            "created_at": self.created_at,
            "created_by": self.created_by,
            "active": bool(self.active)
        }

class InventoryModel(Base):
    __tablename__ = "inventory"

    id = Column(Integer, primary_key=True, autoincrement=True)
    item_code = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    category = Column(String(50), default="Hardware")
    available_qty = Column(Integer, default=0)
    total_qty = Column(Integer, default=0)
    status = Column(String(30), default="Available")
    lab_location = Column(String(50), default="Hardware Lab 104")

    def to_dict(self):
        return {
            "id": self.id,
            "item_code": self.item_code,
            "name": self.name,
            "category": self.category,
            "available_qty": self.available_qty,
            "total_qty": self.total_qty,
            "status": self.status,
            "lab_location": self.lab_location
        }

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_models():
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        now_iso = datetime.now(timezone.utc).isoformat()
        default_users = [
            ("Lead Organizer", "SIH-OWNER-2027", "SIH", "superadmin", "Command Center", "System"),
            ("Floor Volunteer Alex", "VOL-ALEX-2027", "VOL", "volunteer", "Hall A & B", "System"),
            ("Tech Mentor Dr. Ramesh", "MNT-RAMESH-2027", "MNT", "mentor", "Hardware & Cloud", "System"),
            ("Lead Organizer (2026)", "SIH-OWNER-2026", "SIH", "superadmin", "Command Center", "System"),
            ("Floor Volunteer Alex (2026)", "VOL-ALEX-2026", "VOL", "volunteer", "Hall A & B", "System"),
            ("Tech Mentor Dr. Ramesh (2026)", "MNT-RAMESH-2026", "MNT", "mentor", "Hardware & Cloud", "System"),
        ]
        for name, key, prefix, role, dept, creator in default_users:
            kh = hash_key(key)
            if not db.query(UserModel).filter(UserModel.key_hash == kh).first():
                db.add(UserModel(
                    name=name,
                    key_hash=kh,
                    key_prefix=prefix,
                    role=role,
                    department=dept,
                    active=1,
                    created_at=now_iso,
                    created_by=creator
                ))
        db.commit()

        if db.query(InventoryModel).count() == 0:
            default_items = [
                ("ESP32-WROOM", "ESP32 DevKit V1 (Wi-Fi + BLE)", "Dev Boards", 18, 20, "Available", "Hardware Lab 104"),
                ("ARD-UNO-R3", "Arduino Uno Rev3 + Cable", "Dev Boards", 12, 15, "Available", "Hardware Lab 104"),
                ("RPI-4B-4GB", "Raspberry Pi 4 Model B (4GB)", "SBC", 4, 10, "Low Stock", "Hardware Lab 104"),
                ("JUMP-MM-MF", "Jumper Wires 40-pin (M-M / M-F)", "Accessories", 35, 40, "Available", "Hardware Lab 104"),
                ("DMM-FLK-101", "Digital Multimeter + Probes", "Test Equipment", 8, 8, "Available", "Hardware Lab 104"),
                ("SOLDER-STN", "Temperature Controlled Soldering Station", "Bench Tools", 3, 4, "Available", "Hardware Lab 104")
            ]
            for code, name, cat, avail, total, status, loc in default_items:
                db.add(InventoryModel(
                    item_code=code,
                    name=name,
                    category=cat,
                    available_qty=avail,
                    total_qty=total,
                    status=status,
                    lab_location=loc
                ))
            db.commit()
