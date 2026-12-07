import pytest
from fastapi.testclient import TestClient
from datetime import datetime
from app.main import app
from app.database import SessionLocal
from app.models.user import User
from app.models.report import Report
from app.models.rescue_team import RescueTeam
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

def create_pending_report(reporter_user: User, title: str):
    db = SessionLocal()
    try:
        report = Report(
            title=title,
            description="Emergency test case awaiting rescue team acceptance.",
            animal_type="Dog",
            severity="high",
            status="pending",
            latitude=18.56,
            longitude=73.81,
            address="Test incident",
            reporter_id=reporter_user.id
        )
        db.add(report)
        db.commit()
        db.refresh(report)
        return report.id
    finally:
        db.close()

def register_unit(token: str):
    response = client.post("/api/rescue/teams", headers={"Authorization": f"Bearer {token}"}, json={
        "name": "Test Rescue Unit", "contact_phone": "+91 9000000000",
        "latitude": 18.56, "longitude": 73.81,
    })
    assert response.status_code == 201, response.text

def test_accept_pending_rescue_request_workflow():
    # 1. Create reporter citizen and rescue team member
    citizen, citizen_token = create_or_get_user("citizen_reporter_test@rescue.org", "Citizen Reporter", "citizen")
    rescue_member, rescue_token = create_or_get_user("rescue_lead_test@rescue.org", "Rescue Unit Lead", "rescue_team")
    register_unit(rescue_token)

    # 2. Create pending report
    report_id = create_pending_report(citizen, "Trapped Street Dog in Ditch")

    # 3. Verify report is initially visible in Pending requests
    pending_before = client.get("/api/rescue/requests", headers={"Authorization": f"Bearer {rescue_token}"})
    assert pending_before.status_code == 200
    pending_ids_before = [r["id"] for r in pending_before.json()]
    assert report_id in pending_ids_before

    # 4. Rescue team member accepts the request
    accept_res = client.post(
        f"/api/rescue/requests/{report_id}/accept",
        headers={"Authorization": f"Bearer {rescue_token}"}
    )
    assert accept_res.status_code == 200, f"Accept failed: {accept_res.text}"
    data = accept_res.json()
    assert data["id"] == report_id
    assert data["status"] == "accepted"
    assert data["assigned_team_id"] is not None
    assert data["accepted_at"] is not None
    assert data["team_latitude"] is not None
    assert data["team_longitude"] is not None

    # 5. Verify database contains the committed assignment
    db = SessionLocal()
    try:
        saved = db.query(Report).filter(Report.id == report_id).first()
        assert saved is not None
        assert saved.status == "accepted"
        assert saved.assigned_team_id == data["assigned_team_id"]
        assert saved.accepted_at is not None
    finally:
        db.close()

    # 6. Verify report is REMOVED from Pending list
    pending_after = client.get("/api/rescue/requests", headers={"Authorization": f"Bearer {rescue_token}"})
    assert pending_after.status_code == 200
    pending_ids_after = [r["id"] for r in pending_after.json()]
    assert report_id not in pending_ids_after

    # 7. Verify report APPEARS in My Active Rescues list
    my_requests_res = client.get("/api/rescue/my-requests", headers={"Authorization": f"Bearer {rescue_token}"})
    assert my_requests_res.status_code == 200
    my_request_ids = [r["id"] for r in my_requests_res.json()]
    assert report_id in my_request_ids

def test_duplicate_acceptance_rejected():
    citizen, citizen_token = create_or_get_user("citizen_rep_dup@rescue.org", "Citizen Dup", "citizen")
    team1_user, team1_token = create_or_get_user("team1_dup@rescue.org", "Team 1 Lead", "rescue_team")
    team2_user, team2_token = create_or_get_user("team2_dup@rescue.org", "Team 2 Lead", "rescue_team")
    register_unit(team1_token)
    register_unit(team2_token)

    report_id = create_pending_report(citizen, "Injured Cat under bridge")

    # Team 1 accepts successfully
    first_accept = client.post(
        f"/api/rescue/requests/{report_id}/accept",
        headers={"Authorization": f"Bearer {team1_token}"}
    )
    assert first_accept.status_code == 200

    # Team 1 tries to accept the same request again -> 409 Conflict
    second_accept_same_team = client.post(
        f"/api/rescue/requests/{report_id}/accept",
        headers={"Authorization": f"Bearer {team1_token}"}
    )
    assert second_accept_same_team.status_code == 409
    assert "already been accepted" in second_accept_same_team.json()["detail"].lower()

    # Team 2 tries to accept the already-assigned request -> 409 Conflict
    accept_other_team = client.post(
        f"/api/rescue/requests/{report_id}/accept",
        headers={"Authorization": f"Bearer {team2_token}"}
    )
    assert accept_other_team.status_code == 409
    assert "already assigned to another team" in accept_other_team.json()["detail"]

def test_unauthorized_user_cannot_accept():
    citizen, citizen_token = create_or_get_user("regular_citizen_user@rescue.org", "Regular Citizen", "citizen")
    report_id = create_pending_report(citizen, "Animal needing help")

    # Citizen user attempt -> 403 Forbidden
    res_citizen = client.post(
        f"/api/rescue/requests/{report_id}/accept",
        headers={"Authorization": f"Bearer {citizen_token}"}
    )
    assert res_citizen.status_code == 403
    assert "restricted" in res_citizen.json()["detail"].lower()

    # Unauthenticated attempt -> 401 Unauthorized
    res_unauth = client.post(f"/api/rescue/requests/{report_id}/accept")
    assert res_unauth.status_code == 401

def test_nonexistent_request_returns_404():
    rescue_member, rescue_token = create_or_get_user("rescue_404_test@rescue.org", "Rescue 404 Lead", "rescue_team")
    res = client.post(
        "/api/rescue/requests/99999999/accept",
        headers={"Authorization": f"Bearer {rescue_token}"}
    )
    assert res.status_code == 404
    assert "not found" in res.json()["detail"].lower()
