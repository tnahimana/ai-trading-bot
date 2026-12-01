from fastapi.testclient import TestClient
from app.core.config import TradingMode, settings
from app.main import app

client = TestClient(app)


def test_health_endpoint_returns_safe_defaults():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["trading_mode"] in (TradingMode.PAPER.value, TradingMode.TESTNET.value)
    assert data["live_trading_enabled"] is False


def test_internal_status_requires_authentication():
    response = client.get("/internal/v1/status")
    assert response.status_code == 401


def test_internal_status_succeeds_with_valid_token():
    response = client.get(
        "/internal/v1/status",
        headers={"X-Internal-Token": settings.internal_api_token},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["engine_ready"] is True
    assert data["live_allowed"] is False
    assert data["risk_limits"]["max_simultaneous_positions"] == 3
