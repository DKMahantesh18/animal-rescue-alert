import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def get_token(email: str, password: str = "password123"):
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    if res.status_code == 200:
        return res.json()["access_token"]
    return None

def test_websocket_rescue_tracking_flow():
    # 1. Login user & rescue team
    user_token = get_token("user@rescue.org")
    rescue_token = get_token("rescue@rescue.org")
    assert user_token is not None
    assert rescue_token is not None
    rescue_headers = {"Authorization": f"Bearer {rescue_token}"}
    leader_id = client.get("/api/auth/me", headers=rescue_headers).json()["id"]
    unit = next(team for team in client.get("/api/rescue/teams").json() if team["leader_id"] == leader_id)
    reset = client.patch(f"/api/rescue/teams/{unit['id']}", headers=rescue_headers, json={
        "current_latitude": None, "current_longitude": None,
    })
    assert reset.status_code == 200

    # 2. Create distress report in Ballari
    rep_res = client.post("/api/reports", data={
        "title": "Injured Street Dog on Station Road",
        "description": "Dog hit by bike, injured paw",
        "latitude": 15.1394,
        "longitude": 76.9214,
        "address": "Station Road, Ballari, Karnataka",
        "animal_type": "Dog"
    }, headers={"Authorization": f"Bearer {user_token}"})
    assert rep_res.status_code == 201
    report_id = rep_res.json()["id"]

    # 3. Connect WebSocket client as User / Citizen
    with client.websocket_connect(f"/ws/rescue/{report_id}") as websocket:
        # Test ping-pong heartbeat
        websocket.send_text("ping")
        assert websocket.receive_text() == "pong"

        # 4. Rescue team accepts report -> triggers WebSocket status_update broadcast
        accept_res = client.post(
            f"/api/rescue/requests/{report_id}/accept",
            headers={"Authorization": f"Bearer {rescue_token}"}
        )
        assert accept_res.status_code == 200

        # Receive real-time broadcast message on user's WebSocket
        msg_accepted = websocket.receive_json()
        assert msg_accepted["type"] == "status_update"
        assert msg_accepted["report_id"] == report_id
        assert msg_accepted["status"] == "accepted"

        # 5. Rescue team broadcasts moving GPS location -> triggers WebSocket location_update broadcast
        loc_res = client.post(
            f"/api/rescue/requests/{report_id}/location",
            json={"latitude": 15.1410, "longitude": 76.9230},
            headers={"Authorization": f"Bearer {rescue_token}"}
        )
        assert loc_res.status_code == 200

        # Receive real-time telemetry on WebSocket
        msg_loc = websocket.receive_json()
        assert msg_loc["type"] == "location_update"
        assert msg_loc["report_id"] == report_id
        assert msg_loc["latitude"] == 15.1410
        assert msg_loc["longitude"] == 76.9230
        assert msg_loc["distance_km"] is not None
        assert msg_loc["eta_minutes"] is not None

        # 6. Status transition: on_the_way -> arrived -> rescue_in_progress -> rescued -> completed
        status_res = client.patch(
            f"/api/rescue/requests/{report_id}/status",
            json={"status": "on_the_way"},
            headers={"Authorization": f"Bearer {rescue_token}"}
        )
        assert status_res.status_code == 200
        msg_status = websocket.receive_json()
        assert msg_status["type"] == "status_update"
        assert msg_status["status"] == "on_the_way"
