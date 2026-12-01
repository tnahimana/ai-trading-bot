# Nexus AI Trader — System Architecture

## 1. Architectural Overview

**Nexus AI Trader** is an institutional-grade, AI-assisted cryptocurrency spot trading platform for Binance, designed with strict separation of concerns between **management/control plane** (Laravel 12) and **quantitative/AI execution plane** (Python 3.12 + FastAPI).

Live trading is **disabled by default** (`TRADING_MODE=paper` or `testnet`). All financial values use fixed-point `DECIMAL` types, and all order execution is gated by an **independent, deterministic Risk Management Engine** that AI models and LLM agents cannot override.

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        NGINX REVERSE PROXY (TLS)                        │
└───────────────────┬─────────────────────────────────┬───────────────────┘
                    │                                 │
                    ▼                                 ▼
┌───────────────────────────────────────┐ ┌───────────────────────────────┐
│   LARAVEL 12 MANAGEMENT BACKEND       │ │   GRAFANA / PROMETHEUS        │
│   - Livewire 3 + Tailwind + Alpine.js │ │   - Metrics & Alerting        │
│   - TradingView Lightweight Charts    │ └───────────────────────────────┘
│   - Laravel Sanctum (API Auth)        │
│   - Laravel Reverb (WebSockets)       │
│   - Laravel Queues & Scheduler        │
│   - 2FA, RBAC, Audit Logs             │
└───────┬───────────────────────┬───────┘
        │ Authenticated         │ Redis (Queues, Cache,
        │ Internal REST API     │ Distributed Locks, Pub/Sub)
        │ (HMAC / Bearer Token) │
        ▼                       ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                   PYTHON 3.12 AI TRADING ENGINE (FastAPI)               │
│                                                                         │
│  ┌──────────────────┐  ┌──────────────────┐  ┌───────────────────────┐  │
│  │ Market Data      │  │ Feature &        │  │ Regime & Strategy     │  │
│  │ Service (CCXT/WS)│─▶│ Indicator Engine │─▶│ Selection Engine      │  │
│  └──────────────────┘  └──────────────────┘  └───────────┬───────────┘  │
│                                                          ▼              │
│  ┌──────────────────┐  ┌──────────────────┐  ┌───────────────────────┐  │
│  │ Deterministic    │◀─│ Independent Risk │◀─│ ML Inference Engine   │  │
│  │ Execution Worker │  │ Management Engine│  │ (XGBoost/LGBM/PyTorch)│  │
│  └────────┬─────────┘  └──────────────────┘  └───────────────────────┘  │
│           │                                                             │
│           ▼                                                             │
│  ┌──────────────────┐  ┌──────────────────┐  ┌───────────────────────┐  │
│  │ Binance Spot API │  │ Backtesting Lab  │  │ Agentic AI Advisory   │  │
│  │ / Spot Testnet   │  │ (Walk-Forward/MC)│  │ (Read-only, No Exec)  │  │
│  └──────────────────┘  └──────────────────┘  └───────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
        │                                       │
        ▼                                       ▼
┌───────────────────────┐               ┌───────────────────────┐
│       MYSQL 8         │               │   MLflow / Artifacts  │
│   (Financial Ledger)  │               │   (Model Registry)    │
└───────────────────────┘               └───────────────────────┘
```

## 2. Core Design Principles

1. **Control Plane vs. Execution Plane Separation**:
   - **Laravel 12 (`backend/`)**: Handles user authentication (2FA, RBAC, Sanctum), dashboard UI (Livewire 3, Tailwind, Alpine.js, TradingView Lightweight Charts), real-time broadcasting (Reverb), configuration management, notifications (Telegram/Email), audit logging, and job orchestration.
   - **Python 3.12 (`ai-engine/`)**: Handles high-frequency market data ingestion (Binance WebSockets & CCXT), technical indicator computation, ML training/inference (XGBoost, LightGBM, Scikit-learn, PyTorch, Optuna, MLflow), backtesting, market regime detection, deterministic risk checks, and order execution.
2. **Deterministic Risk Authority**:
   - The Risk Management Engine is a deterministic, rule-based service.
   - Neither ML models nor LLM agents can bypass risk limits, modify stop-loss rules, disable cooldowns, or directly access Binance API secrets.
3. **Zero-Trust Credential Isolation**:
   - Binance API keys and secrets are encrypted at rest using AES-256-GCM.
   - Secrets are never logged, never sent to the frontend, and never exposed to LLM agents.
   - Withdrawals, futures, margin, and leverage are explicitly disabled.
4. **Idempotency & Crash Recovery**:
   - Every order uses a deterministic `client_order_id` (UUIDv5 / idempotency key) backed by database unique constraints and Redis distributed locks.
   - On restart, the Execution Worker reconciles open orders and balances with Binance before resuming.
5. **Financial Precision**:
   - All monetary quantities, prices, fees, and PnL values use `DECIMAL(24, 10)` or `DECIMAL(18, 8)` in MySQL and `Decimal` in Python/PHP—never IEEE-754 floating-point arithmetic for ledger balances.

## 3. Directory Structure

```text
ai-trading-bot/
├── README.md
├── ARCHITECTURE.md
├── TASKS.md
├── TRADING_RISK.md
├── .env.example
├── docker-compose.yml
├── .github/
│   └── workflows/
│       └── ci.yml
├── infra/
│   ├── nginx/
│   │   └── default.conf
│   ├── prometheus/
│   │   └── prometheus.yml
│   ├── grafana/
│   │   └── provisioning/
│   └── scripts/
│       ├── backup-db.sh
│       └── restore-db.sh
├── backend/                          # Laravel 12 Management Backend
│   ├── Dockerfile
│   ├── app/
│   │   ├── Console/
│   │   ├── Enums/                    # TradingMode, OrderStatus, MarketRegime, etc.
│   │   ├── Events/                   # Reverb broadcast events
│   │   ├── Http/
│   │   │   ├── Controllers/
│   │   │   └── Middleware/
│   │   ├── Jobs/
│   │   ├── Livewire/                 # Overview, Terminal, AI Center, Strategies, Backtest, Risk, Settings
│   │   ├── Models/
│   │   ├── Repositories/
│   │   └── Services/
│   │       ├── AiEngineClient.php    # Authenticated internal HTTP client
│   │       ├── CredentialVault.php   # AES-256 encryption wrapper
│   │       └── NotificationService.php
│   ├── database/
│   │   ├── migrations/               # 29 normalized tables
│   │   └── seeders/
│   ├── resources/
│   └── tests/
└── ai-engine/                        # Python 3.12 FastAPI AI Trading Engine
    ├── Dockerfile
    ├── requirements.txt
    ├── pyproject.toml
    ├── app/
    │   ├── main.py                   # FastAPI entrypoint & health/metrics endpoints
    │   ├── core/
    │   │   ├── config.py             # Pydantic settings (no live trading by default)
    │   │   ├── security.py           # Internal API auth & HMAC verification
    │   │   ├── logging.py            # Structured JSON logging (secret redaction)
    │   │   └── database.py           # Async SQLAlchemy / MySQL & Redis pools
    │   ├── exchange/                 # Phase 3: Binance Spot & Testnet via CCXT/WS
    │   ├── indicators/               # Phase 4: RSI, MACD, EMA, BB, ATR, ADX, VWAP, OBV, MFI, etc.
    │   ├── regimes/                  # Phase 5: Market regime classification
    │   ├── strategies/               # Phase 4-6: Trend, Mean Reversion, Breakout, Swing, Adaptive
    │   ├── ml/                       # Phase 6: Features, Chronological Split, XGBoost, LGBM, Calibration, MLflow
    │   ├── backtesting/              # Phase 5: Realistic execution, Walk-Forward, Monte Carlo, Optuna
    │   ├── risk/                     # Phase 7: Deterministic risk engine & position sizing
    │   ├── execution/                # Phase 8: Idempotent order manager & reconciliation
    │   └── agents/                   # Phase 9: Read-only advisory & explanation agents
    └── tests/
```

## 4. Internal Communication & Security

- **Laravel → Python**: Authenticated internal REST calls over Docker private network using `X-Internal-Token` + HMAC-SHA256 request signing with timestamp replay protection.
- **Python → Laravel**: Webhooks / Redis Pub/Sub events for real-time order updates, risk alerts, and trade notifications broadcast via Laravel Reverb.
- **Database**: Shared MySQL 8 instance with strict schema ownership; Laravel manages migrations, while Python reads/writes market, signal, order, and model telemetry tables through SQLAlchemy models matching the exact schema.

## 5. Trading Modes

| Mode | Market Data | Execution | Capital | Default |
| :--- | :--- | :--- | :--- | :--- |
| `backtesting` | Historical Candles | Simulated Engine | Virtual | No |
| `paper` | Live Binance WS/REST | Simulated Orderbook | Virtual | **Yes** |
| `testnet` | Binance Spot Testnet | Binance Testnet API | Testnet Funds | No |
| `live` | Binance Spot Production | Binance Spot API | Real Funds | **Locked** |

Unlocking `live` mode requires:
1. Successful out-of-sample backtest validation.
2. Minimum paper-trading evaluation period without critical risk violations.
3. Passing security & API permission verification (withdrawals disabled).
4. Explicit administrator confirmation with 2FA.
