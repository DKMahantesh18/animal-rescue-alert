from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient

from app.config import settings
from app.database import SessionLocal
from app.main import app
from app.models.rescue_team import RescueTeam
from app.models.sms_dispatch import SmsDispatch
from app.models.user import User
from app.utils.security import create_access_token, get_password_hash

client = TestClient(app)


def _create_user_and_team(email: str, full_name: str, phone: str, team_name: str, lat: float, lng: float, status: str = "active"):
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        if not user:
            user = User(
                email=email,
                hashed_password=get_password_hash("password123"),
                full_name=full_name,
                phone=phone,
                role="rescue_team",
            )
            db.add(user)
            db.commit()
            db.refresh(user)

        team = db.query(RescueTeam).filter(RescueTeam.leader_id == user.id).first()
        if not team:
            team = RescueTeam(
                name=team_name,
                contact_phone=phone,
                address=f"{team_name} HQ",
                district="Ballari",
                taluk="Ballari",
                latitude=lat,
                longitude=lng,
                current_latitude=lat,
                current_longitude=lng,
                area_of_operation="Ballari Region",
                status=status,
                leader_id=user.id,
            )
            db.add(team)
        else:
            team.name = team_name
            team.contact_phone = phone
            team.latitude = lat
            team.longitude = lng
            team.status = status
        db.commit()
        db.refresh(team)

        token = create_access_token(data={"sub": user.email, "id": user.id, "role": user.role})
        return user.id, team.id, token
    finally:
        db.close()


def _get_citizen_token():
    res = client.post("/api/auth/login", json={"email": "user@rescue.org", "password": "password123"})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def test_sms_nearest_two_dispatch_reject_escalation_and_atomic_accept():
    # Use a distinct coordinate region (Bengaluru ~12.9716, 77.5946) so our 3 test teams are strictly the 3 nearest!
    _, team1_id, _ = _create_user_and_team(
        "sms_team1@rescue.org", "SMS Team 1", "+919000000001", "Bengaluru Nearest 1", 12.9720, 77.5950
    )
    _, team2_id, _ = _create_user_and_team(
        "sms_team2@rescue.org", "SMS Team 2", "+919000000002", "Bengaluru Nearest 2", 12.9800, 77.6000
    )
    _, team3_id, _ = _create_user_and_team(
        "sms_team3@rescue.org", "SMS Team 3", "+919000000003", "Bengaluru Next Nearest 3", 13.0200, 77.6400
    )
    # Inactive team even closer must NOT receive SMS
    _, inactive_team_id, _ = _create_user_and_team(
        "sms_inactive@rescue.org", "SMS Inactive", "+919000000099", "Inactive Team", 12.9717, 77.5947, status="offline"
    )

    citizen_token = _get_citizen_token()

    sent_sms_calls = []

    async def fake_twilio_post(self, url, data=None, auth=None, **kwargs):
        sent_sms_calls.append({"url": url, "to": data["To"], "from": data["From"], "body": data["Body"]})
        mock_resp = MagicMock()
        mock_resp.status_code = 201
        mock_resp.json.return_value = {"sid": f"SM_TEST_{len(sent_sms_calls)}"}
        return mock_resp

    with patch.object(settings, "TWILIO_ACCOUNT_SID", "AC_TEST_SID"), \
         patch.object(settings, "TWILIO_AUTH_TOKEN", "TEST_TOKEN"), \
         patch.object(settings, "TWILIO_FROM_NUMBER", "+15005550006"), \
         patch("httpx.AsyncClient.post", new=fake_twilio_post):

        # 1. Citizen creates injured animal report -> triggers SMS to ONLY 2 nearest active teams
        res = client.post(
            "/api/reports",
            headers={"Authorization": f"Bearer {citizen_token}"},
            data={
                "title": "Injured Dog at MG Road",
                "description": "Front paw bleeding severely near metro exit",
                "animal_type": "Dog",
                "latitude": 12.9716,
                "longitude": 77.5946,
                "address": "MG Road, Bengaluru, Karnataka",
            },
        )
        assert res.status_code == 201, res.text
        report = res.json()
        report_id = report["id"]

        # Verify EXACTLY 2 SMS messages sent to the 2 nearest registered numbers (never inactive, never 3rd yet)
        assert len(sent_sms_calls) == 2
        recipients = {c["to"] for c in sent_sms_calls}
        assert recipients == {"+919000000001", "+919000000002"}
        assert "+919000000099" not in recipients
        assert "+919000000003" not in recipients

        # Verify required SMS content in every dispatched SMS
        for call in sent_sms_calls:
            body = call["body"]
            assert f"#{report_id}" in body
            assert f"REQ-{report_id}" in body
            assert "Dog" in body
            assert "Front paw bleeding severely" in body
            assert "MG Road, Bengaluru, Karnataka" in body
            assert "https://www.google.com/maps?q=12.971600,77.594600" in body
            assert f"ACCEPT {report_id}" in body
            assert f"REJECT {report_id}" in body

        # 2. Team 1 replies REJECT via Twilio form webhook -> automatically notifies 3rd nearest team!
        rej_res = client.post(
            "/api/sms/webhook",
            data={
                "AccountSid": "AC_TEST_SID",
                "MessageSid": "SM_INBOUND_1",
                "From": "+919000000001",
                "Body": f"REJECT {report_id}",
            },
        )
        assert rej_res.status_code == 200
        assert "application/xml" in rej_res.headers["content-type"]
        assert "Bengaluru Next Nearest 3" in rej_res.text

        # Verify 3rd SMS was automatically sent to Team 3's registered mobile number
        assert len(sent_sms_calls) == 3
        assert sent_sms_calls[2]["to"] == "+919000000003"

        # 3. Connect User Tracking WebSocket & NGO Feed WebSocket, then Team 2 replies ACCEPT
        with client.websocket_connect(f"/ws/rescues/{report_id}") as user_ws, \
             client.websocket_connect("/ws/rescues/feed") as feed_ws:
            user_ws.send_text("ping")
            assert user_ws.receive_text() == "pong"

            acc_res = client.post(
                "/api/sms/webhook",
                json={"from_number": "+919000000002", "body": f"ACCEPT {report_id}"},
            )
            assert acc_res.status_code == 200, acc_res.text
            acc_data = acc_res.json()
            assert acc_data["ok"] is True
            assert acc_data["status"] == "accepted"
            assert acc_data["assigned_team_id"] == team2_id

            # Real-time WebSocket updates received on BOTH User & NGO dashboards
            user_msg = user_ws.receive_json()
            assert user_msg["type"] == "status_update"
            assert user_msg["status"] == "accepted"
            assert user_msg["rescue_team_id"] == team2_id

            feed_events = [feed_ws.receive_json()["type"], feed_ws.receive_json()["type"], feed_ws.receive_json()["type"]]
            assert "status_update" in feed_events
            assert "request_accepted" in feed_events
            assert "sms_update" in feed_events

        # 4. Team 3 tries to reply ACCEPT afterwards -> MUST NOT be able to accept already-claimed request!
        late_acc = client.post(
            "/api/sms/webhook",
            json={"from_number": "+919000000003", "body": f"ACCEPT {report_id}"},
        )
        assert late_acc.status_code == 200
        assert late_acc.json()["ok"] is False
        assert late_acc.json()["status"] == "already_assigned"

        # 5. Unregistered phone number cannot accept or reject
        stranger = client.post(
            "/api/sms/webhook",
            json={"from_number": "+919999999999", "body": f"ACCEPT {report_id}"},
        )
        assert stranger.status_code == 200
        assert stranger.json()["ok"] is False
        assert stranger.json()["status"] == "unauthorized_phone"

        # Verify DB state synchronization
        track = client.get(
            f"/api/rescues/{report_id}/tracking",
            headers={"Authorization": f"Bearer {citizen_token}"},
        )
        assert track.status_code == 200
        assert track.json()["status"] == "accepted"
        assert track.json()["team_id"] == team2_id

        db = SessionLocal()
        try:
            dispatches = {
                d.team_id: d.response_status
                for d in db.query(SmsDispatch).filter(SmsDispatch.report_id == report_id).all()
            }
            assert dispatches[team1_id] == "rejected"
            assert dispatches[team2_id] == "accepted"
            assert dispatches[team3_id] == "expired"
        finally:
            db.close()
