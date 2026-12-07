from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
from app.main import app
from app.database import SessionLocal
from app.models.rescue_gps import RescueGPSLog
from app.models.rescue_team import RescueTeam

client = TestClient(app)


def get_auth_token(email: str, password: str = "password123"):
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def get_or_register_rescue_token(email: str, full_name: str, password: str = "password123"):
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    if res.status_code == 200:
        return res.json()["access_token"]
    reg = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": full_name,
            "phone": "+91 9845054321",
            "role": "rescue_team",
        },
    )
    assert reg.status_code in (200, 201), reg.text
    return get_auth_token(email, password)


def test_full_zomato_style_realtime_tracking_workflow():
    user_token = get_auth_token("user@rescue.org")
    rescue_token = get_auth_token("rescue@rescue.org")
    siruguppa_token = get_or_register_rescue_token("rescue_unit_2@rescue.org", "Rapid K9 Response 2")

    ANIMAL_LAT = 15.16550
    ANIMAL_LNG = 76.84999

    # Connect NGO feed WebSocket before report submission (TEST 1)
    with client.websocket_connect("/ws/rescues/feed") as feed_ws:
        # TEST 1: User submits rescue report -> verify it appears on NGO feed & pending list
        report_res = client.post(
            "/api/reports",
            data={
                "title": "Zomato-Style Tracking Test Dog",
                "description": "Dog injured near BITM main road",
                "latitude": ANIMAL_LAT,
                "longitude": ANIMAL_LNG,
                "address": "BITM Campus, Ballari",
                "animal_type": "Dog",
            },
            headers={"Authorization": f"Bearer {user_token}"},
        )
        assert report_res.status_code == 201, report_res.text
        report = report_res.json()
        rescue_id = report["id"]
        assert report["status"] == "pending"

        feed_msg = feed_ws.receive_json()
        assert feed_msg["type"] == "new_report"
        assert feed_msg["report"]["id"] == rescue_id
        # Consume optional sms_update event emitted when nearest-2 SMS dispatches are created
        feed_sms = feed_ws.receive_json()
        assert feed_sms["type"] == "sms_update"

        pending_res = client.get("/api/rescue/requests", headers={"Authorization": f"Bearer {rescue_token}"})
        assert pending_res.status_code == 200
        assert any(r["id"] == rescue_id for r in pending_res.json())

        # Connect User tracking WebSocket room
        with client.websocket_connect(f"/ws/rescues/{rescue_id}") as user_ws:
            user_ws.send_text("ping")
            assert user_ws.receive_text() == "pong"

            # TEST 2: NGO accepts via canonical POST /api/reports/{report_id}/accept
            accept_res = client.post(
                f"/api/reports/{rescue_id}/accept",
                headers={"Authorization": f"Bearer {rescue_token}"},
            )
            assert accept_res.status_code == 200, accept_res.text
            accepted = accept_res.json()
            assert accepted["status"] == "accepted"
            assert accepted["assigned_team_id"] is not None

            assert client.get("/api/reports?my_reports_only=true").status_code == 401
            for token, expected_ids in [(user_token, {rescue_id}), (rescue_token, set())]:
                cases = client.get("/api/reports?my_reports_only=true", headers={"Authorization": f"Bearer {token}"})
                assert cases.status_code == 200
                assert ({case["id"] for case in cases.json()} & {rescue_id}) == expected_ids

            # Verify WebSocket room & feed both receive acceptance updates
            ws_status = user_ws.receive_json()
            assert ws_status["type"] == "status_update"
            assert ws_status["status"] == "accepted"

            feed_event_types = {feed_ws.receive_json()["type"], feed_ws.receive_json()["type"]}
            assert "status_update" in feed_event_types
            assert "request_accepted" in feed_event_types

            route_url = f"/api/rescues/{rescue_id}/route"
            tracking_url = f"/api/rescues/{rescue_id}/tracking"
            route = {
                "geometry": {"coordinates": [[76.9292, 15.1388], [76.899, 15.15], [ANIMAL_LNG, ANIMAL_LAT]]},
                "distance": 9600,
                "duration": 780,
            }
            assert client.put(route_url, json=route, headers={"Authorization": f"Bearer {user_token}"}).status_code == 403
            assert client.put(route_url, json=route, headers={"Authorization": f"Bearer {siruguppa_token}"}).status_code == 403
            saved_route = client.put(route_url, json=route, headers={"Authorization": f"Bearer {rescue_token}"})
            assert saved_route.status_code == 200, saved_route.text
            assert user_ws.receive_json() == {"type": "route_update", "report_id": rescue_id}
            customer_view = client.get(tracking_url, headers={"Authorization": f"Bearer {user_token}"}).json()
            driver_view = client.get(tracking_url, headers={"Authorization": f"Bearer {rescue_token}"}).json()
            assert customer_view["route"] == driver_view["route"] == saved_route.json()
            assert customer_view["reporter_phone"] is None
            assert customer_view["can_manage"] is False
            assert driver_view["reporter_phone"]
            assert driver_view["can_manage"] is True

            # TEST 3: Another team cannot accept the same request (atomic 409 Conflict)
            conflict_res = client.post(
                f"/api/reports/{rescue_id}/accept",
                headers={"Authorization": f"Bearer {siruguppa_token}"},
            )
            assert conflict_res.status_code == 409

            # Other team cannot broadcast GPS for unassigned rescue (403 Forbidden)
            unauth_loc = client.post(
                f"/api/rescues/{rescue_id}/location",
                json={"latitude": 15.15, "longitude": 76.90, "accuracy": 12.0},
                headers={"Authorization": f"Bearer {siruguppa_token}"},
            )
            assert unauth_loc.status_code == 403

            # Invalid GPS coordinates & poor accuracy rejected
            bad_acc = client.post(
                f"/api/rescues/{rescue_id}/location",
                json={"latitude": 15.15, "longitude": 76.90, "accuracy": 5000.0},
                headers={"Authorization": f"Bearer {rescue_token}"},
            )
            assert bad_acc.status_code == 400

            bad_null_island = client.post(
                f"/api/rescues/{rescue_id}/location",
                json={"latitude": 0.0, "longitude": 0.0, "accuracy": 10.0},
                headers={"Authorization": f"Bearer {rescue_token}"},
            )
            assert bad_null_island.status_code == 400

            # TEST 4, 5, 6: Move rescue team GPS & verify User & NGO WebSockets + Distance/ETA updates
            t0 = datetime.now(timezone.utc)
            local_time = t0.astimezone(timezone(timedelta(hours=5, minutes=30)))
            loc1 = client.post(
                f"/api/rescues/{rescue_id}/location",
                json={
                    "latitude": 15.150000,
                    "longitude": 76.890000,
                    "accuracy": 14.5,
                    "timestamp": local_time.isoformat(),
                },
                headers={"Authorization": f"Bearer {rescue_token}"},
            )
            assert loc1.status_code == 200, loc1.text

            ws_loc1 = user_ws.receive_json()
            assert ws_loc1["type"] == "location_update"
            assert ws_loc1["latitude"] == 15.150000
            assert ws_loc1["longitude"] == 76.890000
            assert ws_loc1["accuracy"] == 14.5
            assert datetime.fromisoformat(ws_loc1["timestamp"]) == t0
            assert ws_loc1["distance_km"] > 0
            assert ws_loc1["eta_minutes"] >= 1
            # Ensure sensitive citizen PII is never leaked on WebSocket
            assert "email" not in ws_loc1
            assert "reporter_phone" not in ws_loc1

            feed_loc1 = feed_ws.receive_json()
            assert feed_loc1["type"] == "location_update"
            assert feed_loc1["latitude"] == 15.150000

            demo = client.post(
                f"/api/rescues/{rescue_id}/location",
                json={"latitude": 15.156, "longitude": 76.88, "is_demo": True,
                      "timestamp": (t0 + timedelta(seconds=3)).isoformat()},
                headers={"Authorization": f"Bearer {rescue_token}"},
            )
            assert demo.status_code == 200
            citizen_demo = user_ws.receive_json()
            assert citizen_demo == feed_ws.receive_json()
            assert citizen_demo["is_demo"] is True
            assert citizen_demo["latitude"] == 15.156
            assert citizen_demo["longitude"] == 76.88
            with client.websocket_connect(f"/ws/rescues/{rescue_id}") as reconnected_ws:
                assert reconnected_ws.receive_json()["is_demo"] is True
            details = client.get(f"/api/rescues/{rescue_id}/tracking", headers={"Authorization": f"Bearer {user_token}"})
            assert details.status_code == 200
            assert details.json()["location_is_demo"] is True
            assert details.json()["animal_latitude"] == ANIMAL_LAT
            with SessionLocal() as db:
                unit = db.get(RescueTeam, accepted["assigned_team_id"])
                assert (unit.current_latitude, unit.current_longitude) == (15.150000, 76.890000)
                assert db.query(RescueGPSLog).filter(RescueGPSLog.rescue_id == rescue_id).count() == 1

            # Second GPS movement closer to animal
            loc2 = client.post(
                f"/api/rescues/{rescue_id}/location",
                json={
                    "latitude": 15.162000,
                    "longitude": 76.855000,
                    "accuracy": 9.0,
                    "timestamp": (t0 + timedelta(seconds=5)).isoformat(),
                },
                headers={"Authorization": f"Bearer {rescue_token}"},
            )
            assert loc2.status_code == 200
            ws_loc2 = user_ws.receive_json()
            assert ws_loc2["latitude"] == 15.162000
            assert ws_loc2["is_demo"] is False
            assert ws_loc2["distance_km"] < ws_loc1["distance_km"]
            _ = feed_ws.receive_json()

            # Verify rescue details & GPS history log in DB
            details_res = client.get(
                f"/api/rescues/{rescue_id}",
                headers={"Authorization": f"Bearer {user_token}"},
            )
            assert details_res.status_code == 200
            assert details_res.json()["animal_latitude"] == ANIMAL_LAT
            assert details_res.json()["team_latitude"] == 15.162000

            db = SessionLocal()
            try:
                logs_count = db.query(RescueGPSLog).filter(RescueGPSLog.rescue_id == rescue_id).count()
                assert logs_count >= 2
            finally:
                db.close()

            # TEST 7: Status transitions + invalid backward transition guard
            s_otw = client.patch(
                f"/api/rescues/{rescue_id}/status",
                json={"status": "on_the_way"},
                headers={"Authorization": f"Bearer {rescue_token}"},
            )
            assert s_otw.status_code == 200
            assert user_ws.receive_json()["status"] == "on_the_way"
            _ = feed_ws.receive_json()

            s_arrived = client.patch(
                f"/api/rescues/{rescue_id}/status",
                json={"status": "arrived"},
                headers={"Authorization": f"Bearer {rescue_token}"},
            )
            assert s_arrived.status_code == 200
            assert user_ws.receive_json()["status"] == "arrived"
            _ = feed_ws.receive_json()

            # Backward status transition must be rejected
            invalid_back = client.patch(
                f"/api/rescues/{rescue_id}/status",
                json={"status": "accepted"},
                headers={"Authorization": f"Bearer {rescue_token}"},
            )
            assert invalid_back.status_code == 400

            # TEST 8: Complete rescue -> tracking stops
            for st in ["rescue_in_progress", "rescued", "completed"]:
                st_res = client.patch(
                    f"/api/rescues/{rescue_id}/status",
                    json={"status": st},
                    headers={"Authorization": f"Bearer {rescue_token}"},
                )
                assert st_res.status_code == 200
                assert user_ws.receive_json()["status"] == st
                _ = feed_ws.receive_json()

            # GPS updates after completion must be rejected (409)
            after_done_loc = client.post(
                f"/api/rescues/{rescue_id}/location",
                json={
                    "latitude": 15.165000,
                    "longitude": 76.851000,
                    "accuracy": 8.0,
                    "timestamp": (t0 + timedelta(seconds=15)).isoformat(),
                },
                headers={"Authorization": f"Bearer {rescue_token}"},
            )
            assert after_done_loc.status_code == 409

    # TEST 9: Reconnect WebSocket -> immediately receives latest persisted snapshot
    with client.websocket_connect(f"/ws/rescues/{rescue_id}") as reconnected_ws:
        snapshot = reconnected_ws.receive_json()
        assert snapshot["report_id"] == rescue_id
        assert snapshot["status"] == "completed"
        assert snapshot["latitude"] == 15.162000
        assert snapshot["longitude"] == 76.855000
