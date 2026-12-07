import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from fastapi.testclient import TestClient
from app.main import app
from app.services.notification_service import notification_service
from app.config import settings

client = TestClient(app)

def get_auth_token():
    login_res = client.post(
        "/api/auth/login",
        json={"email": "user@rescue.org", "password": "password123"}
    )
    assert login_res.status_code == 200
    return login_res.json()["access_token"]

def test_html_email_template_content():
    html = notification_service.build_rescue_alert_html(
        report_id=999,
        animal_type="Dog",
        ai_injury_status="Injury Detected (MobileNetV2 AI Model)",
        description="Limping stray dog near fountain",
        latitude=40.7128,
        longitude=-74.0060,
        status="pending",
        address="Central Park South"
    )
    assert "#999" in html
    assert "Dog" in html
    assert "Injury Detected" in html
    assert "40.71280" in html
    assert "-74.00600" in html
    assert "Central Park South" in html
    assert "Open Rescue Command Dashboard" in html

@pytest.mark.anyio
async def test_report_creation_unconfigured_smtp():
    token = get_auth_token()
    with patch.object(settings, "MAIL_SERVER", ""):
        res = client.post(
            "/api/reports",
            headers={"Authorization": f"Bearer {token}"},
            data={
                "title": "Unconfigured SMTP Incident",
                "description": "Found a trapped kitten under porch",
                "animal_type": "Cat",
                "latitude": 34.0522,
                "longitude": -118.2437,
                "address": "Los Angeles, CA"
            }
        )
        assert res.status_code == 201
        data = res.json()
        assert data["notification_status"] == "not_configured"
        assert data["title"] == "Unconfigured SMTP Incident"

@pytest.mark.anyio
async def test_report_creation_with_mocked_smtp_success():
    token = get_auth_token()
    mock_send = AsyncMock()
    
    with patch.object(settings, "MAIL_SERVER", "smtp.mockserver.com"),          patch.object(settings, "MAIL_USERNAME", "testuser@mock.org"),          patch.object(settings, "MAIL_PASSWORD", "mockpassword123"),          patch("fastapi_mail.FastMail.send_message", mock_send):
        
        res = client.post(
            "/api/reports",
            headers={"Authorization": f"Bearer {token}"},
            data={
                "title": "Mocked SMTP Success Incident",
                "description": "Injured bird unable to fly",
                "animal_type": "Dog",
                "latitude": 51.5074,
                "longitude": -0.1278,
                "address": "Trafalgar Square, London"
            }
        )
        assert res.status_code == 201
        data = res.json()
        assert data["notification_status"] == "sent"
        assert mock_send.called
        
        # Verify sent message content
        sent_msg = mock_send.call_args[0][0]
        assert "EMERGENCY RESCUE ALERT" in sent_msg.subject
        assert f"#{data['id']}" in sent_msg.subject
        assert str(data["id"]) in sent_msg.body
        assert "51.5074" in sent_msg.body

@pytest.mark.anyio
async def test_report_creation_with_mocked_smtp_failure():
    token = get_auth_token()
    mock_send = AsyncMock(side_effect=Exception("ConnectionRefusedError: SMTP Server Down"))
    
    with patch.object(settings, "MAIL_SERVER", "smtp.mockserver.com"),          patch.object(settings, "MAIL_USERNAME", "testuser@mock.org"),          patch.object(settings, "MAIL_PASSWORD", "mockpassword123"),          patch("fastapi_mail.FastMail.send_message", mock_send):
        
        # Report creation MUST succeed even if email server fails
        res = client.post(
            "/api/reports",
            headers={"Authorization": f"Bearer {token}"},
            data={
                "title": "SMTP Down Incident",
                "description": "Stray cow blocking highway lane",
                "animal_type": "Cow",
                "latitude": 28.6139,
                "longitude": 77.2090,
                "address": "New Delhi, India"
            }
        )
        assert res.status_code == 201
        data = res.json()
        assert data["notification_status"] == "failed"
        assert data["title"] == "SMTP Down Incident"

@pytest.mark.anyio
async def test_duplicate_email_prevention():
    # Mark report ID as sent and ensure it is not sent again
    mock_send = AsyncMock()
    with patch.object(settings, "MAIL_SERVER", "smtp.mockserver.com"),          patch.object(settings, "MAIL_USERNAME", "testuser@mock.org"),          patch.object(settings, "MAIL_PASSWORD", "mockpassword123"),          patch("fastapi_mail.FastMail.send_message", mock_send):
        
        # First send
        status1 = await notification_service.send_rescue_report_alert(
            report_id=7777,
            animal_type="Dog",
            description="Test dog",
            latitude=10.0,
            longitude=20.0,
            status="pending"
        )
        assert status1 == "sent"
        assert mock_send.call_count == 1
        
        # Retry send for same report ID
        status2 = await notification_service.send_rescue_report_alert(
            report_id=7777,
            animal_type="Dog",
            description="Test dog",
            latitude=10.0,
            longitude=20.0,
            status="pending"
        )
        assert status2 == "sent"
        # call_count must remain 1 (no duplicate sent)
        assert mock_send.call_count == 1
