import pytest
from datetime import datetime, timedelta
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def get_auth_token(email: str, password: str = "password123"):
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    if res.status_code == 200:
        return res.json()["access_token"]
    return None

def test_rescue_tracking_isolation_and_fixed_destination():
    # 1. Citizen creates report with known coordinates
    user_token = get_auth_token("user@rescue.org")
    assert user_token is not None

    ANIMAL_LAT = 15.1394
    ANIMAL_LNG = 76.9214

    report_res = client.post(
        "/api/reports",
        data={
            "title": "Injured Cat on Rooftop",
            "description": "Fell from roof, urgent help needed",
            "latitude": ANIMAL_LAT,
            "longitude": ANIMAL_LNG,
            "address": "Bellary City Center, Karnataka",
            "animal_type": "Cat"
        },
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert report_res.status_code == 201
    report = report_res.json()
    report_id = report["id"]
    assert report["latitude"] == ANIMAL_LAT
    assert report["longitude"] == ANIMAL_LNG

    # 2. Rescue team accepts request
    rescue_token = get_auth_token("rescue@rescue.org")
    assert rescue_token is not None

    accept_res = client.post(
        f"/api/rescue/requests/{report_id}/accept",
        headers={"Authorization": f"Bearer {rescue_token}"}
    )
    assert accept_res.status_code == 200
    accepted = accept_res.json()
    assert accepted["status"] == "accepted"
    # Destination animal coordinates MUST remain unchanged
    assert accepted["latitude"] == ANIMAL_LAT
    assert accepted["longitude"] == ANIMAL_LNG

    # 3. Send successive vehicle GPS updates
    gps_updates = [
        {"latitude": 15.1410, "longitude": 76.9230},
        {"latitude": 15.1435, "longitude": 76.9245},
        {"latitude": 15.1460, "longitude": 76.9260}
    ]

    base_time = datetime.utcnow()
    for i, coords in enumerate(gps_updates):
        t = (base_time + timedelta(seconds=i * 10)).isoformat()
        loc_res = client.post(
            f"/api/rescue/requests/{report_id}/location",
            json={
                "latitude": coords["latitude"],
                "longitude": coords["longitude"],
                "timestamp": t
            },
            headers={"Authorization": f"Bearer {rescue_token}"}
        )
        assert loc_res.status_code == 200
        res_data = loc_res.json()
        # Animal coordinates must NEVER change
        assert res_data["latitude"] == ANIMAL_LAT
        assert res_data["longitude"] == ANIMAL_LNG
        # Team vehicle coordinates must reflect current update
        assert res_data["team_latitude"] == coords["latitude"]
        assert res_data["team_longitude"] == coords["longitude"]

    # 4. Verify tracking endpoint returns separate coordinates
    track_res = client.get(
        f"/api/rescue/requests/{report_id}/tracking",
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert track_res.status_code == 200
    tracking = track_res.json()
    assert tracking["animal_latitude"] == ANIMAL_LAT
    assert tracking["animal_longitude"] == ANIMAL_LNG
    assert tracking["team_latitude"] == gps_updates[-1]["latitude"]
    assert tracking["team_longitude"] == gps_updates[-1]["longitude"]
    assert tracking["distance_km"] is not None
    assert tracking["eta_minutes"] is not None

    # 5. Out-of-order rejection test:
    # Send a stale packet with an older timestamp
    stale_time = (base_time - timedelta(minutes=5)).isoformat()
    stale_res = client.post(
        f"/api/rescue/requests/{report_id}/location",
        json={
            "latitude": 12.0000,
            "longitude": 75.0000,
            "timestamp": stale_time
        },
        headers={"Authorization": f"Bearer {rescue_token}"}
    )
    assert stale_res.status_code == 200
    # Must NOT overwrite with stale coordinates
    stale_check = client.get(
        f"/api/rescue/requests/{report_id}/tracking",
        headers={"Authorization": f"Bearer {user_token}"}
    )
    stale_data = stale_check.json()
    assert stale_data["team_latitude"] == gps_updates[-1]["latitude"]
    assert stale_data["team_longitude"] == gps_updates[-1]["longitude"]
    assert stale_data["animal_latitude"] == ANIMAL_LAT

    # 6. Coordinate bounds validation (-90 <= lat <= 90, -180 <= lng <= 180)
    invalid_lat_res = client.post(
        f"/api/rescue/requests/{report_id}/location",
        json={"latitude": 95.0, "longitude": 76.0},
        headers={"Authorization": f"Bearer {rescue_token}"}
    )
    assert invalid_lat_res.status_code == 422

    invalid_lng_res = client.post(
        f"/api/rescue/requests/{report_id}/location",
        json={"latitude": 15.0, "longitude": 200.0},
        headers={"Authorization": f"Bearer {rescue_token}"}
    )
    assert invalid_lng_res.status_code == 422
    completed = client.patch(f"/api/rescues/{report_id}/status", json={"status": "completed"},
                             headers={"Authorization": f"Bearer {rescue_token}"})
    assert completed.status_code == 200

def test_multi_mission_isolation():
    user_token = get_auth_token("user@rescue.org")
    rescue_token = get_auth_token("rescue@rescue.org")
    second_token = get_auth_token("siruguppa@rescue.org")

    # Create Case A
    res_a = client.post(
        "/api/reports",
        data={
            "title": "Case A Dog",
            "description": "Fractured leg",
            "latitude": 15.1394,
            "longitude": 76.9214,
            "animal_type": "Dog"
        },
        headers={"Authorization": f"Bearer {user_token}"}
    )
    case_a_id = res_a.json()["id"]

    # Create Case B
    res_b = client.post(
        "/api/reports",
        data={
            "title": "Case B Bird",
            "description": "Injured wing",
            "latitude": 15.622,
            "longitude": 76.885,
            "animal_type": "Bird"
        },
        headers={"Authorization": f"Bearer {user_token}"}
    )
    case_b_id = res_b.json()["id"]

    # Each case is within its assigned unit's dispatch radius.
    assignments = [(case_a_id, rescue_token), (case_b_id, second_token)]
    for case_id, token in assignments:
        response = client.post(f"/api/rescue/requests/{case_id}/accept", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200, response.text

    # Update Case A location
    client.post(
        f"/api/rescue/requests/{case_a_id}/location",
        json={"latitude": 15.5555, "longitude": 76.5555},
        headers={"Authorization": f"Bearer {rescue_token}"}
    )

    # Check Case A
    track_a = client.get(f"/api/rescue/requests/{case_a_id}/tracking", headers={"Authorization": f"Bearer {user_token}"}).json()
    assert track_a["animal_latitude"] == 15.1394
    assert track_a["animal_longitude"] == 76.9214
    assert track_a["team_latitude"] == 15.5555
    assert track_a["team_longitude"] == 76.5555

    # Check Case B - must NOT have been contaminated by Case A update
    track_b = client.get(f"/api/rescue/requests/{case_b_id}/tracking", headers={"Authorization": f"Bearer {user_token}"}).json()
    assert track_b["animal_latitude"] == 15.622
    assert track_b["animal_longitude"] == 76.885
    assert track_b["team_latitude"] != 15.5555
    assert track_b["team_id"] != track_a["team_id"]

    for case_id, token in assignments:
        completed = client.patch(f"/api/rescues/{case_id}/status", json={"status": "completed"},
                                 headers={"Authorization": f"Bearer {token}"})
        assert completed.status_code == 200
