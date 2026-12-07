import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_register_user():
    response = client.post(
        "/api/auth/register",
        json={
            "email": "testuser_pytest@example.com",
            "password": "TestPassword123!",
            "full_name": "Test User",
            "phone": "+1234567890",
            "role": "user"
        }
    )
    assert response.status_code in [201, 400]
    if response.status_code == 201:
        data = response.json()
        assert data["email"] == "testuser_pytest@example.com"
        assert data["full_name"] == "Test User"

def test_login_user():
    # Attempt login with seeded user
    response = client.post(
        "/api/auth/login",
        json={
            "email": "user@rescue.org",
            "password": "password123"
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["user"]["email"] == "user@rescue.org"
