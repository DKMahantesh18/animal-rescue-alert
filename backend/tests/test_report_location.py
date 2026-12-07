import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.database import SessionLocal
from app.models.user import User
from app.models.report import Report
from app.utils.security import create_access_token

client = TestClient(app)

def get_auth_token():
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == "test_location_user@example.com").first()
        if not user:
            user = db.query(User).filter(User.email == "citizen@example.com").first()
        if not user:
            user = User(
                email="test_location_user@example.com",
                full_name="Location Test User",
                hashed_password="fakehashpassword123",
                role="citizen"
            )
            db.add(user)
            db.commit()
            db.refresh(user)
        token = create_access_token(data={"sub": user.email, "role": user.role})
        return token
    finally:
        db.close()

def test_report_creation_and_coordinates_retrieval():
    token = get_auth_token()
    headers = {"Authorization": f"Bearer {token}"}

    known_lat = 15.1394
    known_lng = 76.9214
    known_title = "Distressed Calf Near Medical College"
    known_address = "Cantonment, Ballari, Karnataka"

    # Submit report with exact coordinates
    response = client.post(
        "/api/reports",
        data={
            "title": known_title,
            "description": "Injured calf limping by the side of the road.",
            "animal_type": "Cow",
            "latitude": str(known_lat),
            "longitude": str(known_lng),
            "address": known_address
        },
        headers=headers
    )

    assert response.status_code == 201, f"Failed to create report: {response.text}"
    created = response.json()
    assert created["id"] is not None
    assert abs(created["latitude"] - known_lat) < 1e-4
    assert abs(created["longitude"] - known_lng) < 1e-4
    assert created["address"] == known_address
    assert created["animal_type"] == "Cow"

    # Verify listing reports returns exact coordinates
    list_res = client.get("/api/reports")
    assert list_res.status_code == 200
    reports = list_res.json()
    matching = [r for r in reports if r["id"] == created["id"]]
    assert len(matching) == 1
    report = matching[0]
    assert abs(report["latitude"] - known_lat) < 1e-4
    assert abs(report["longitude"] - known_lng) < 1e-4
    assert report["latitude"] != 40.7128, "Coordinates should never be default New York / Newark"
    assert report["longitude"] != -74.0060, "Coordinates should never be default New York / Newark"

def test_all_existing_reports_have_valid_coordinates():
    response = client.get("/api/reports")
    assert response.status_code == 200
    reports = response.json()
    for report in reports:
        assert "latitude" in report
        assert "longitude" in report
        assert isinstance(report["latitude"], (float, int))
        assert isinstance(report["longitude"], (float, int))
        assert -90.0 <= report["latitude"] <= 90.0
        assert -180.0 <= report["longitude"] <= 180.0
