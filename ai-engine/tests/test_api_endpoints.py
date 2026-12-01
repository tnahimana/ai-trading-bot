from fastapi.testclient import TestClient
from app.core.config import settings
from app.main import app

client = TestClient(app)


def test_internal_risk_evaluate_endpoint():
    response = client.post(
        "/internal/v1/risk/evaluate",
        headers={"X-Internal-Token": settings.internal_api_token},
        json={
            "symbol": "BTC/USDT",
            "entry_price": "50000",
            "stop_loss_price": "49500",
            "take_profit_price": "51500",
            "total_equity_usdt": "10000",
            "available_balance_usdt": "10000",
            "peak_equity_usdt": "10000",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["approved"] is True
    assert data["reward_to_risk_ratio"] == "3.00"
