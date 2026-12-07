from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_active_units_within_radius_can_claim_multiple_reports_exclusively():
    citizen = client.post("/api/auth/login", json={"email": "user@rescue.org", "password": "password123"})
    citizen_headers = {"Authorization": f"Bearer {citizen.json()['access_token']}"}

    def register_unit(label, phone, lat, status="ACTIVE", longitude=76.9292, zone="Ballari"):
        email = f"dispatch_{label}@example.com"
        credentials = {"email": email, "password": "password123"}
        response = client.post("/api/auth/register", json={
            **credentials, "full_name": f"Dispatch {label}", "phone": phone, "role": "rescue_team",
        })
        assert response.status_code == 201, response.text
        login = client.post("/api/auth/login", json=credentials)
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        if status is None:
            return headers, None
        team = client.post("/api/rescue/teams", headers=headers, json={
            "name": f"Dispatch {label}", "contact_phone": phone,
            "latitude": lat, "longitude": longitude, "status": status, "district": zone,
        })
        assert team.status_code == 201, team.text
        assert team.json()["district"] == "Ballari"
        return headers, team.json()["id"]

    first, first_id = register_unit("first", "+91 9000000001", 15.1388, zone=" Bellary ")
    second, second_id = register_unit("second", "+91 9000000002", 15.19, longitude=76.90, zone="Belagallu")
    third, third_id = register_unit("third", "+91 9000000003", 15.20)
    offline, _ = register_unit("offline", "+91 9000000004", 15.14, "offline")
    unregistered, _ = register_unit("unregistered", "+91 9000000005", 15.14, None)
    unlocated, _ = register_unit("unlocated", "+91 9000000006", None)
    away_from_base = client.patch(f"/api/rescue/teams/{first_id}", headers=first, json={
        "current_latitude": 12.97, "current_longitude": 77.59,
    })
    assert away_from_base.status_code == 200, away_from_base.text

    def submit(lat=15.1656, lng=76.8503):
        response = client.post("/api/reports", headers=citizen_headers, data={
            "title": "Injured animal nearby", "description": "Animal needs help",
            "latitude": lat, "longitude": lng, "address": "Test incident, Belagallu", "animal_type": "Dog",
        })
        assert response.status_code == 201, response.text
        assert response.json()["address"] == "Test incident, Ballari"
        return response.json()["id"]

    def pending(headers):
        response = client.get("/api/rescue/requests", headers=headers)
        assert response.status_code == 200, response.text
        return {report["id"]: report["distance_km"] for report in response.json()}

    def dashboard_pending(headers):
        response = client.get("/api/rescue/requests?include_unavailable=true", headers=headers)
        assert response.status_code == 200, response.text
        return {report["id"]: report for report in response.json()}

    def claim(headers, report_id):
        return client.post(f"/api/reports/{report_id}/accept", headers=headers)

    def can_accept_details(headers, report_id):
        response = client.get(f"/api/reports/{report_id}", headers=headers)
        assert response.status_code == 200, response.text
        return response.json()["can_accept"]

    report_one, report_two = submit(), submit()
    farther_report = submit(15.70)
    distant_report = submit(15.85)
    recommendations = client.get(f"/api/rescue/requests/{report_one}/nearby-teams")
    assert {first_id, second_id, third_id} <= {unit["id"] for unit in recommendations.json()}
    nearby = client.get("/api/rescue/nearby-teams", params={"latitude": 15.1656, "longitude": 76.8503})
    assert nearby.json() == recommendations.json()
    assert 8 < pending(first)[report_one] < 10
    assert 60 < pending(first)[farther_report] < 75
    assert can_accept_details(first, farther_report) is True
    visible = dashboard_pending(first)
    assert visible[report_one]["can_accept"] is True
    assert visible[distant_report]["can_accept"] is False
    assert visible[distant_report]["distance_km"] is None
    assert can_accept_details(first, report_one) is True
    assert can_accept_details(first, distant_report) is False
    assert can_accept_details(citizen_headers, report_one) is False
    assert can_accept_details(third, report_one) is True
    for headers in (offline, unregistered, unlocated):
        assert report_one not in pending(headers)
        assert dashboard_pending(headers)[report_one]["can_accept"] is False
        assert can_accept_details(headers, report_one) is False
        assert claim(headers, report_one).status_code in (403, 409)
    assert claim(first, distant_report).status_code == 409

    # Two eligible units racing for the same report get one assignment.
    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(lambda headers: claim(headers, report_one), (first, second)))
    assert sorted(response.status_code for response in responses) == [200, 409]
    assigned = next(response.json() for response in responses if response.status_code == 200)
    for headers in (first, second, third):
        assert report_one not in dashboard_pending(headers)
        assert can_accept_details(headers, report_one) is False
    tracking = client.get(f"/api/rescues/{report_one}/tracking", headers=citizen_headers)
    assert tracking.json()["team_id"] == assigned["assigned_team_id"]

    concurrent_cases = [report_two, farther_report, submit(), submit(), submit()]
    with ThreadPoolExecutor(max_workers=2) as executor:
        accepted = list(executor.map(lambda report_id: claim(first, report_id), concurrent_cases))
    assert all(response.status_code == 200 for response in accepted), [r.text for r in accepted]
    my_requests = client.get("/api/rescue/my-requests", headers=first).json()
    assert set(concurrent_cases) <= {report["id"] for report in my_requests if report["status"] == "accepted"}
    assert can_accept_details(first, submit()) is True
