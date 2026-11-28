import pytest
from fastapi.testclient import TestClient

from app.main import app, motor


@pytest.fixture(scope="session")
def cliente():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def mot(cliente):
    return motor()
