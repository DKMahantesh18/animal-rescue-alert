import os
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import engine, Base, SessionLocal
from app.routes.auth import router as auth_router
from app.routes.reports import router as reports_router
from app.routes.rescue import router as rescue_router, rescues_router
from app.routes.notifications import router as notifications_router
from app.routes.sms import router as sms_router
from app.models.user import User
from app.models.rescue_team import RescueTeam
from app.models.report import Report
from app.models.report_timeline import ReportTimeline
from app.models.notification import Notification
from app.models.rescue_gps import RescueGPSLog
from app.models.sms_dispatch import SmsDispatch
from app.utils.security import get_password_hash

from sqlalchemy import text

# Create tables
Base.metadata.create_all(bind=engine)

def migrate_db():
    with engine.connect() as conn:
        # Migrate reports table
        for col, col_type in [
            ("accepted_at", "DATETIME"),
            ("completed_at", "DATETIME"),
            ("team_latitude", "FLOAT"),
            ("team_longitude", "FLOAT"),
            ("team_accuracy", "FLOAT"),
            ("location_is_demo", "BOOLEAN NOT NULL DEFAULT FALSE"),
            ("last_location_update", "DATETIME"),
            ("rescue_route", "JSON"),
        ]:
            try:
                conn.execute(text(f"ALTER TABLE reports ADD COLUMN {col} {col_type}"))
                conn.commit()
            except Exception:
                pass

        for idx_sql in [
            "CREATE INDEX IF NOT EXISTS ix_reports_status ON reports (status)",
            "CREATE INDEX IF NOT EXISTS ix_reports_assigned_team_id ON reports (assigned_team_id)",
            "CREATE INDEX IF NOT EXISTS ix_reports_reporter_id ON reports (reporter_id)",
        ]:
            try:
                conn.execute(text(idx_sql))
                conn.commit()
            except Exception:
                pass

        # Migrate rescue_teams table
        for col, col_type in [
            ("address", "VARCHAR(200)"),
            ("district", "VARCHAR(100)"),
            ("taluk", "VARCHAR(100)"),
            ("latitude", "FLOAT"),
            ("longitude", "FLOAT"),
            ("current_latitude", "FLOAT"),
            ("current_longitude", "FLOAT"),
        ]:
            try:
                conn.execute(text(f"ALTER TABLE rescue_teams ADD COLUMN {col} {col_type}"))
                conn.commit()
            except Exception:
                pass

migrate_db()

def seed_db():
    db = SessionLocal()
    try:
        if db.query(User).count() == 0:
            # Create Demo Citizens
            demo_user = User(
                email="user@rescue.org",
                hashed_password=get_password_hash("password123"),
                full_name="Priya Sharma",
                phone="+91 9876543210",
                role="user"
            )
            # Demo Rescue Team 1 (Ballari)
            demo_rescue_user = User(
                email="rescue@rescue.org",
                hashed_password=get_password_hash("password123"),
                full_name="Ballari Rescue Leader",
                phone="+91 9845012345",
                role="rescue_team"
            )
            # Demo Rescue Team 2 (Siruguppa)
            demo_siruguppa_user = User(
                email="siruguppa@rescue.org",
                hashed_password=get_password_hash("password123"),
                full_name="Siruguppa Rescue Leader",
                phone="+91 9845054321",
                role="rescue_team"
            )
            # Demo Rescue Team 3 (Hospet)
            demo_hospet_user = User(
                email="hospet@rescue.org",
                hashed_password=get_password_hash("password123"),
                full_name="Hospet Rescue Leader",
                phone="+91 9845098765",
                role="rescue_team"
            )
            # Demo Admin
            demo_admin_user = User(
                email="admin@rescue.org",
                hashed_password=get_password_hash(settings.DEMO_ADMIN_PASSWORD or "password123"),
                full_name="System Administrator",
                phone="+91 9800011122",
                role="admin"
            )
            db.add_all([demo_user, demo_rescue_user, demo_siruguppa_user, demo_hospet_user, demo_admin_user])
            db.commit()
            db.refresh(demo_user)
            db.refresh(demo_rescue_user)
            db.refresh(demo_siruguppa_user)
            db.refresh(demo_hospet_user)
            db.refresh(demo_admin_user)

            # Create Real Rescue Teams with Real Registered Geographical Coordinates
            team_ballari = RescueTeam(
                name="Ballari Animal Rescue NGO",
                contact_phone="+91 9845012345",
                address="Ballari Old Town, Ballari",
                district="Ballari",
                taluk="Ballari",
                latitude=15.1388,
                longitude=76.9292,
                current_latitude=15.1388,
                current_longitude=76.9292,
                area_of_operation="Ballari City & Surrounding Areas",
                status="active",
                leader_id=demo_rescue_user.id
            )
            team_siruguppa = RescueTeam(
                name="Siruguppa Wildlife & Animal Care",
                contact_phone="+91 9845054321",
                address="Main Bazaar Road, Siruguppa",
                district="Ballari",
                taluk="Siruguppa",
                latitude=15.6300,
                longitude=76.8900,
                current_latitude=15.6300,
                current_longitude=76.8900,
                area_of_operation="Siruguppa Taluk",
                status="active",
                leader_id=demo_siruguppa_user.id
            )
            team_hospet = RescueTeam(
                name="Hospet Animal Protection Force",
                contact_phone="+91 9845098765",
                address="College Circle, Hosapete",
                district="Vijayanagara",
                taluk="Hosapete",
                latitude=15.2689,
                longitude=76.3909,
                current_latitude=15.2689,
                current_longitude=76.3909,
                area_of_operation="Hosapete & Hampi Region",
                status="active",
                leader_id=demo_hospet_user.id
            )
            db.add_all([team_ballari, team_siruguppa, team_hospet])
            db.commit()

    finally:
        db.close()

# Ensure seed runs on module load
seed_db()

@asynccontextmanager
async def lifespan(app: FastAPI):
    seed_db()
    yield

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Emergency Response & Geo-Tracking System for Animal Welfare",
    lifespan=lifespan
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Ensure uploads directory exists and mount static files
os.makedirs(settings.UPLOADS_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.UPLOADS_DIR), name="uploads")

# Include API Routers
app.include_router(auth_router, prefix=settings.API_V1_STR)
app.include_router(reports_router, prefix=settings.API_V1_STR)
app.include_router(rescue_router, prefix=settings.API_V1_STR)
app.include_router(rescues_router, prefix=settings.API_V1_STR)
app.include_router(notifications_router, prefix=settings.API_V1_STR)
app.include_router(sms_router, prefix=settings.API_V1_STR)

from fastapi import WebSocket, WebSocketDisconnect
from app.services.websocket_manager import rescue_ws_manager
from app.utils.geo import calculate_haversine_km, calculate_eta_minutes


def _build_ws_snapshot(report_id: int):
    db = SessionLocal()
    try:
        report = db.query(Report).filter(Report.id == report_id).first()
        if not report or report.assigned_team_id is None:
            return None
        eff_lat = report.team_latitude
        eff_lng = report.team_longitude
        if (eff_lat is None or eff_lng is None) and report.assigned_team:
            eff_lat = report.assigned_team.latitude
            eff_lng = report.assigned_team.longitude
        dist = calculate_haversine_km(eff_lat, eff_lng, report.latitude, report.longitude) if eff_lat is not None else None
        eta = calculate_eta_minutes(dist) if dist is not None else None
        return {
            "type": "location_update" if eff_lat is not None and eff_lng is not None else "status_update",
            "report_id": report.id,
            "rescue_id": report.id,
            "rescue_team_id": report.assigned_team_id,
            "rescue_team_name": report.assigned_team.name if report.assigned_team else None,
            "rescue_team_phone": report.assigned_team.contact_phone if report.assigned_team else None,
            "latitude": eff_lat,
            "longitude": eff_lng,
            "accuracy": report.team_accuracy,
            "is_demo": report.location_is_demo,
            "distance_km": dist,
            "eta_minutes": eta,
            "status": report.status,
            "timestamp": report.last_location_update.isoformat() if report.last_location_update else None,
        }
    finally:
        db.close()


@app.websocket("/ws/rescue-feed")
@app.websocket("/ws/rescues/feed")
@app.websocket("/api/ws/rescues/feed")
async def websocket_rescue_feed(websocket: WebSocket):
    """WebSocket room for NGO dashboards to receive real-time new reports, claims, and telemetry updates."""
    await rescue_ws_manager.connect_feed(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        rescue_ws_manager.disconnect_feed(websocket)
    except Exception:
        rescue_ws_manager.disconnect_feed(websocket)


@app.websocket("/ws/rescue/{report_id}")
@app.websocket("/ws/rescues/{report_id}")
@app.websocket("/api/ws/rescue/{report_id}")
@app.websocket("/api/ws/rescues/{report_id}")
async def websocket_rescue_tracking(websocket: WebSocket, report_id: int):
    """
    WebSocket endpoint for real-time delivery-style rescue vehicle tracking and status updates.
    Immediately sends the latest persisted GPS & status snapshot on connect/reconnect.
    """
    snapshot = _build_ws_snapshot(report_id)
    await rescue_ws_manager.connect(websocket, report_id, initial_snapshot=snapshot)
    try:
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        rescue_ws_manager.disconnect(websocket, report_id)
    except Exception:
        rescue_ws_manager.disconnect(websocket, report_id)

@app.get("/health")
def health():
    return {
        "message": "Welcome to Animal Rescue Alert REST API",
        "docs": "/docs",
        "health": "OK"
    }


@app.get("/")
def root():
    if settings.FRONTEND_DIST_DIR:
        return FileResponse(Path(settings.FRONTEND_DIST_DIR) / "index.html", headers={"Cache-Control": "no-cache"})
    return health()


if settings.FRONTEND_DIST_DIR:
    frontend_dir = Path(settings.FRONTEND_DIST_DIR)
    frontend_index = frontend_dir / "index.html"
    app.mount("/assets", StaticFiles(directory=frontend_dir / "assets"), name="frontend-assets")

    @app.api_route("/{page_path:path}", methods=["GET", "HEAD"], include_in_schema=False)
    def frontend_page(request: Request, page_path: str):
        reserved_prefixes = (settings.API_V1_STR.lstrip("/"), "uploads", "ws")
        if page_path.split("/", 1)[0] in reserved_prefixes or "text/html" not in request.headers.get("accept", ""):
            raise HTTPException(status_code=404, detail="Not Found")
        return FileResponse(frontend_index, headers={"Cache-Control": "no-cache"})
