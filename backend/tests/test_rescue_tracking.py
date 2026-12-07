import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def get_auth_token(email: str, password: str = "password123"):
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    if res.status_code == 200:
        return res.json()["access_token"]
    return None

def test_rescue_pipeline_and_live_tracking():
    # 1. Login as user and create a distress report
    user_token = get_auth_token("user@rescue.org")
    assert user_token is not None, "User login failed"

    report_res = client.post(
        "/api/reports",
        data={
            "title": "Injured Street Dog Near Junction",
            "description": "Dog unable to walk, injured front leg",
            "latitude": 15.1394,
            "longitude": 76.9214,
            "address": "Bellary Junction, Karnataka",
            "animal_type": "Dog"
        },
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert report_res.status_code == 201
    report = report_res.json()
    report_id = report["id"]
    assert report["status"] == "pending"
    assert report["assigned_team_id"] is None

    # 2. Login as Rescue Team
    rescue_token = get_auth_token("rescue@rescue.org")
    assert rescue_token is not None, "Rescue team login failed"

    # Verify pending requests contains the new report
    pending_res = client.get(
        "/api/rescue/requests",
        headers={"Authorization": f"Bearer {rescue_token}"}
    )
    assert pending_res.status_code == 200
    pending_ids = [r["id"] for r in pending_res.json()]
    assert report_id in pending_ids

    # 3. Rescue Team Accepts the request
    accept_res = client.post(
        f"/api/rescue/requests/{report_id}/accept",
        headers={"Authorization": f"Bearer {rescue_token}"}
    )
    assert accept_res.status_code == 200
    accepted_data = accept_res.json()
    assert accepted_data["status"] == "accepted"
    assert accepted_data["assigned_team_id"] is not None
    assert accepted_data["accepted_at"] is not None

    # 4. Attempt to accept again with another user/role to verify atomic 409 conflict
    # Create or use a second rescue user
    client.post(
        "/api/auth/register",
        json={
            "email": "rescue_unit_2@rescue.org",
            "password": "password123",
            "full_name": "Rapid K9 Response 2",
            "phone": "+91 9888877777",
            "role": "rescue_team"
        }
    )
    rescue_token_2 = get_auth_token("rescue_unit_2@rescue.org")
    if rescue_token_2:
        conflict_res = client.post(
            f"/api/rescue/requests/{report_id}/accept",
            headers={"Authorization": f"Bearer {rescue_token_2}"}
        )
        assert conflict_res.status_code == 409
        assert "Rescue request already assigned to another team." in conflict_res.json()["detail"]

    # 5. Rescue team broadcasts live GPS coordinates
    loc_res = client.post(
        f"/api/rescue/requests/{report_id}/location",
        json={"latitude": 15.1450, "longitude": 76.9250},
        headers={"Authorization": f"Bearer {rescue_token}"}
    )
    assert loc_res.status_code == 200
    assert loc_res.json()["team_latitude"] == 15.1450
    assert loc_res.json()["team_longitude"] == 76.9250

    # 6. User accesses real-time live tracking endpoint
    tracking_res = client.get(
        f"/api/rescue/requests/{report_id}/tracking",
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert tracking_res.status_code == 200
    tracking = tracking_res.json()
    assert tracking["report_id"] == report_id
    assert tracking["animal_latitude"] == 15.1394
    assert tracking["team_latitude"] == 15.1450
    assert tracking["distance_km"] is not None
    assert tracking["distance_km"] > 0
    assert tracking["eta_minutes"] is not None
    assert tracking["eta_minutes"] >= 1
    assert tracking["team_name"] is not None

    # 7. Status progression: on_the_way -> arrived -> rescue_in_progress -> rescued -> completed
    for st in ["on_the_way", "arrived", "rescue_in_progress", "rescued", "completed"]:
        status_res = client.patch(
            f"/api/rescue/requests/{report_id}/status",
            json={"status": st},
            headers={"Authorization": f"Bearer {rescue_token}"}
        )
        assert status_res.status_code == 200
        assert status_res.json()["status"] == st

    # 8. Completed status verification
    final_tracking = client.get(
        f"/api/rescue/requests/{report_id}/tracking",
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert final_tracking.status_code == 200
    assert final_tracking.json()["status"] == "completed"


def test_bitm_ballari_ngo_distance_and_tracking():
    """
    Tests exact user scenario:
    Animal at BITM College: (15.16550, 76.84999)
    Ballari NGO Base: (15.1388, 76.9292)
    Distance should be ~9.01 km.
    After acceptance, initial team coordinates must be base coordinates (15.1388, 76.9292),
    NEVER copied from the animal coordinates (15.16550, 76.84999), and distance != 0.
    """
    user_token = get_auth_token("user@rescue.org")
    rescue_token = get_auth_token("rescue@rescue.org")
    rescue_headers = {"Authorization": f"Bearer {rescue_token}"}
    leader_id = client.get("/api/auth/me", headers=rescue_headers).json()["id"]
    unit = next(team for team in client.get("/api/rescue/teams").json() if team["leader_id"] == leader_id)
    reset = client.patch(f"/api/rescue/teams/{unit['id']}", headers=rescue_headers, json={
        "current_latitude": None, "current_longitude": None,
    })
    assert reset.status_code == 200

    # 1. Citizen creates distress report at BITM College
    report_res = client.post(
        "/api/reports",
        data={
            "title": "Injured Dog at BITM College",
            "description": "Dog near main entrance with paw injury",
            "latitude": 15.16550,
            "longitude": 76.84999,
            "address": "BITM College Campus, Gooty Road, Ballari",
            "animal_type": "Dog"
        },
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert report_res.status_code == 201
    report = report_res.json()
    report_id = report["id"]

    # 2. Rescue team views pending requests - distance must be approx 9.01 km
    pending_res = client.get("/api/rescue/requests", headers={"Authorization": f"Bearer {rescue_token}"})
    assert pending_res.status_code == 200
    p_rep = next(r for r in pending_res.json() if r["id"] == report_id)
    assert p_rep["distance_km"] is not None
    assert round(p_rep["distance_km"], 2) == 9.01
    assert p_rep["eta_minutes"] is not None
    assert p_rep["eta_minutes"] >= 15

    # 3. Rescue team accepts request
    accept_res = client.post(f"/api/rescue/requests/{report_id}/accept", headers={"Authorization": f"Bearer {rescue_token}"})
    assert accept_res.status_code == 200
    acc_data = accept_res.json()
    
    # Verify initial rescue team coordinates are the registered NGO base coordinates
    assert acc_data["team_latitude"] == 15.1388
    assert acc_data["last_location_update"] is None
    assert acc_data["team_longitude"] == 76.9292
    assert acc_data["team_latitude"] != acc_data["latitude"]  # MUST NOT equal animal latitude!
    assert acc_data["team_longitude"] != acc_data["longitude"] # MUST NOT equal animal longitude!
    assert round(acc_data["distance_km"], 2) == 9.01

    # 4. User views tracking - must show 9.01 km and distinct coordinates
    track_res = client.get(f"/api/rescue/requests/{report_id}/tracking", headers={"Authorization": f"Bearer {user_token}"})
    assert track_res.status_code == 200
    track_data = track_res.json()
    assert track_data["animal_latitude"] == 15.16550
    assert track_data["animal_longitude"] == 76.84999
    assert track_data["team_latitude"] == 15.1388
    assert track_data["team_longitude"] == 76.9292
    assert round(track_data["distance_km"], 2) == 9.01
    assert track_data["eta_minutes"] == 15
    completed = client.patch(f"/api/rescues/{report_id}/status", headers=rescue_headers, json={"status": "completed"})
    assert completed.status_code == 200
