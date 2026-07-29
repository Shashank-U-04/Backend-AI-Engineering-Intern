"""Shared test fixtures.

The store is a single object shared by the whole process, so without a
reset between tests a task created in one test would leak into the next
and the suite would pass or fail depending on the order it ran in.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.store import store


@pytest.fixture
def client() -> TestClient:
    """A test client backed by a freshly reseeded store."""
    store.reset()
    return TestClient(app)
