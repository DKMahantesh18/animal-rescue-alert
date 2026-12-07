from fastapi.testclient import TestClient
from app.database import SessionLocal
from app.main import app
from app.models.report import Report
from app.models.user import User

client = TestClient(app)

def test_list_reports():
    response = client.get("/api/reports")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)

def test_get_single_report():
    with SessionLocal() as db:
        reporter = db.query(User).filter_by(email="user@rescue.org").one()
        report = Report(
            title="Rescue report for lookup",
            description="Test fixture",
            animal_type="Dog",
            latitude=15.1655,
            longitude=76.84999,
            reporter_id=reporter.id,
        )
        db.add(report)
        db.commit()
        try:
            response = client.get(f"/api/reports/{report.id}")
            assert response.status_code == 200
            assert response.json()["id"] == report.id
        finally:
            db.delete(report)
            db.commit()

def test_classify_image(recognized_animal):
    import io
    from PIL import Image
    
    # Create simple in-memory test image
    img = Image.new("RGB", (64, 64), color=(73, 109, 137))
    img_byte_arr = io.BytesIO()
    img.save(img_byte_arr, format='JPEG')
    img_byte_arr.seek(0)
    
    response = client.post(
        "/api/reports/classify",
        files={"file": ("test.jpg", img_byte_arr, "image/jpeg")},
        data={"animal_type": "Dog"}
    )
    assert response.status_code == 200
    data = response.json()
    assert "animal_type" in data
    assert "is_injured" in data
    assert "confidence" in data
    assert isinstance(data["is_injured"], bool)
    assert isinstance(data["confidence"], (int, float))
