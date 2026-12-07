import pytest
from fastapi.testclient import TestClient
from datetime import datetime
from app.main import app
from app.database import SessionLocal
from app.models.user import User
from app.models.report import Report
from app.utils.security import create_access_token

client = TestClient(app)

def create_or_get_user(email: str, full_name: str, role: str):
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        if not user:
            user = User(
                email=email,
                full_name=full_name,
                hashed_password="hashed_pw_test_123",
                role=role
            )
            db.add(user)
            db.commit()
            db.refresh(user)
        token = create_access_token(data={"sub": user.email, "role": user.role})
        return user, token
    finally:
        db.close()


def create_test_report(reporter_user: User, title: str, animal: str = "Cat", severity: str = "critical",
                       latitude=15.1394, longitude=76.9214):
    db = SessionLocal()
    try:
        report = Report(
            title=title,
            description="Emergency test case for timeline and nearby units verification.",
            animal_type=animal,
            severity=severity,
            status="pending",
            latitude=latitude,
            longitude=longitude,
            address="DC Office Circle, Ballari",
            reporter_id=reporter_user.id
        )
        db.add(report)
        db.commit()
        db.refresh(report)
        return report.id
    finally:
        db.close()


def test_rescue_timeline_endpoint():
    citizen, citizen_token = create_or_get_user("citizen_timeline_test@example.com", "Timeline Citizen", "citizen")
    rescue_user, rescue_token = create_or_get_user("rescue_timeline_test@example.com", "Timeline Rescuer", "rescue_team")

    report_id = create_test_report(citizen, "Injured Kitten near City Park", animal="Cat", latitude=17.45, longitude=78.39)

    # Fetch initial timeline
    headers = {"Authorization": f"Bearer {citizen_token}"}
    resp = client.get(f"/api/reports/{report_id}/timeline", headers=headers)
    assert resp.status_code == 200, resp.text
    timeline_events = resp.json()
    assert isinstance(timeline_events, list)
    assert len(timeline_events) >= 1
    assert any(e["status"] in ["pending", "reported", "created"] for e in timeline_events)

    # Accept request
    rescue_headers = {"Authorization": f"Bearer {rescue_token}"}
    registered = client.post("/api/rescue/teams", headers=rescue_headers, json={
        "name": "Timeline Rescue Unit", "contact_phone": "+91 9000000010",
        "latitude": 17.45, "longitude": 78.39,
    })
    assert registered.status_code == 201, registered.text
    accept_resp = client.post(f"/api/rescue/requests/{report_id}/accept", headers=rescue_headers)
    assert accept_resp.status_code == 200

    # Status update to en_route
    client.patch(
        f"/api/rescue/tracking/{report_id}/status",
        headers=rescue_headers,
        json={"status": "on_the_way", "notes": "Dispatched emergency responder"}
    )

    # Fetch updated timeline
    updated_resp = client.get(f"/api/reports/{report_id}/timeline", headers=headers)
    assert updated_resp.status_code == 200
    updated_events = updated_resp.json()
    event_statuses = [e["status"] for e in updated_events]
    assert "accepted" in event_statuses or "on_the_way" in event_statuses


def test_nearby_rescue_teams_ranking():
    citizen, citizen_token = create_or_get_user("nearby_citizen_test@example.com", "Nearby Citizen", "citizen")
    report_id = create_test_report(citizen, "Trapped Calf in Canal", animal="Cow", latitude=21.15, longitude=79.08)
    team_ids = []
    for name, phone, latitude in [("near", "+91 9900112233", 21.16), ("farther", "+91 9900445566", 21.38)]:
        _, token = create_or_get_user(f"{name}_unit@example.com", f"{name} Unit Lead", "rescue_team")
        registered = client.post("/api/rescue/teams", headers={"Authorization": f"Bearer {token}"}, json={
            "name": name, "contact_phone": phone, "latitude": latitude, "longitude": 79.08,
        })
        assert registered.status_code == 201, registered.text
        team_ids.append(registered.json()["id"])

    response = client.get(f"/api/rescue/requests/{report_id}/nearby-teams",
                          headers={"Authorization": f"Bearer {citizen_token}"})
    assert response.status_code == 200, response.text
    nearby_teams = response.json()
    assert [team["id"] for team in nearby_teams] == team_ids
    assert nearby_teams[0]["distance_km"] < nearby_teams[1]["distance_km"]
    assert nearby_teams[0]["distance_km"] < 5.0
    assert nearby_teams[0]["eta_minutes"] is not None


def test_notifications_system():
    user, user_token = create_or_get_user("notify_test_user@example.com", "Notification Test User", "citizen")
    headers = {"Authorization": f"Bearer {user_token}"}

    # Fetch notifications list
    resp = client.get("/api/notifications", headers=headers)
    assert resp.status_code == 200, resp.text
    notifications = resp.json()
    assert isinstance(notifications, list)

    # Mark all read
    read_resp = client.patch("/api/notifications/read-all", headers=headers)
    assert read_resp.status_code == 200
    assert "marked as read" in read_resp.json().get("message", "").lower()

    # Verify all notifications for user are now read
    resp_after = client.get("/api/notifications", headers=headers)
    assert resp_after.status_code == 200
    after_list = resp_after.json()
    assert all(n["is_read"] is True for n in after_list if n.get("user_id") == user.id)


def test_dashboard_stats_live_db_analytics():
    resp = client.get("/api/rescue/dashboard-stats")
    assert resp.status_code == 200, resp.text
    stats = resp.json()

    assert "total_reports" in stats
    assert "pending_emergencies" in stats
    assert "in_progress" in stats
    assert "rescued_count" in stats
    assert "active_teams" in stats
    assert "total_users" in stats
    assert "species_breakdown" in stats
    assert "severity_breakdown" in stats
    assert "resolution_rate" in stats
    assert isinstance(stats["resolution_rate"], (int, float))
    assert isinstance(stats["species_breakdown"], dict)
    assert isinstance(stats["severity_breakdown"], dict)
