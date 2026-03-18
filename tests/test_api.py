"""Tests for inference API."""

import pytest
from fastapi.testclient import TestClient


# Note: These tests require the model to be loaded.
# For CI, mock the model server.

def test_health_endpoint():
    """Test that the app can be imported."""
    from inference.api.main import app
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
