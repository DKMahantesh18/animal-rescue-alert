import os
import shutil
import tempfile
import pytest

_TEST_DB_DIR = tempfile.mkdtemp(prefix="animal_rescue_pytest_")
_TEST_DB_PATH = os.path.join(_TEST_DB_DIR, "test_app.db")
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB_PATH}"


@pytest.fixture(autouse=True)
def disable_live_notifications(monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "MAIL_SERVER", None)
    monkeypatch.setattr(settings, "TWILIO_ACCOUNT_SID", None)


@pytest.fixture
def recognized_animal(monkeypatch):
    from app.ml import subject_gate

    monkeypatch.setattr(subject_gate.animal_classifier, "predict", lambda *args, **kwargs: {
        "animal_type": "Dog",
        "predicted_species": "Dog",
        "confidence": 0.75,
        "is_confident": True,
        "is_ai_classified": True,
    })
    monkeypatch.setattr(subject_gate, "has_person", lambda _: False)


@pytest.fixture(scope="session", autouse=True)
def cleanup_test_database():
    yield
    try:
        from app.database import engine
        engine.dispose()
    except Exception:
        pass
    shutil.rmtree(_TEST_DB_DIR, ignore_errors=True)
