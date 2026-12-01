# Nexus AI Trader

**Nexus AI Trader** is a production-oriented, AI-assisted Binance Spot trading platform built with **Laravel 12** (Management Plane) and **Python 3.12 / FastAPI** (Quantitative & AI Execution Plane).

> [!IMPORTANT]
> **Live trading is disabled by default.** The platform defaults to `paper` (simulated) or `testnet` (Binance Spot Testnet) mode. Never enable live trading without completing out-of-sample validation, paper-trading verification, and security checks.

## Architecture Summary

- **Management Backend (`backend/`)**: Laravel 12, PHP 8.3+, Livewire 3, Tailwind CSS, Alpine.js, TradingView Lightweight Charts, Laravel Sanctum, Laravel Reverb, Laravel Queues & Scheduler.
- **AI Trading Engine (`ai-engine/`)**: Python 3.12, FastAPI, XGBoost, LightGBM, Scikit-learn, PyTorch, Pandas, NumPy, CCXT, Optuna, MLflow.
- **Infrastructure (`infra/`, `docker-compose.yml`)**: MySQL 8, Redis, Nginx, Prometheus, Grafana, GitHub Actions CI/CD.

See [ARCHITECTURE.md](file:///Users/nahimana/Documents/workspace/ai-trading-bot/ARCHITECTURE.md) for the full system design, [TASKS.md](file:///Users/nahimana/Documents/workspace/ai-trading-bot/TASKS.md) for implementation progress, and [TRADING_RISK.md](file:///Users/nahimana/Documents/workspace/ai-trading-bot/TRADING_RISK.md) for financial risk controls.

## Quick Start (Local Development)

### 1. Environment Configuration
```bash
cp .env.example .env
```

### 2. Laravel Management Backend
```bash
cd backend
composer install
cp .env.example .env
php artisan key:generate
php artisan migrate --seed
npm install && npm run build
php artisan serve
```

### 3. Python AI Trading Engine
```bash
cd ai-engine
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8001
```

### 4. Docker Compose (Production / Staging)
```bash
docker compose up -d --build
```

## Running Tests

- **Laravel**: `cd backend && php artisan test`
- **Python AI Engine**: `cd ai-engine && .venv/bin/pytest`

All automated tests mock exchange interactions and never execute real trades.
