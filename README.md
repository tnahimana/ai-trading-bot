# Nexus AI Trader

![Laravel 12](https://img.shields.io/badge/Laravel_12-FF2D20?style=flat-square&logo=laravel&logoColor=white)
![Livewire 3](https://img.shields.io/badge/Livewire_3-FB70A9?style=flat-square&logo=livewire&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white)
![Python 3.12](https://img.shields.io/badge/Python_3.12-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white)

**Nexus AI Trader** is a production-oriented, AI-assisted Binance Spot trading platform built with **Laravel 12** (Management Plane) and **Python 3.12 / FastAPI** (Quantitative & AI Execution Plane).

> [!IMPORTANT]
> **Live trading is disabled by default.** The platform defaults to `paper` (simulated) or `testnet` (Binance Spot Testnet) mode. Never enable live trading without completing out-of-sample validation, paper-trading verification, and security checks.

## Architecture Summary

- **Management Backend (`backend/`)**: Laravel 12, PHP 8.3+, Livewire 3, Tailwind CSS, Alpine.js, TradingView Lightweight Charts, Laravel Sanctum, Laravel Reverb, Laravel Queues & Scheduler.
- **AI Trading Engine (`ai-engine/`)**: Python 3.12, FastAPI, XGBoost, LightGBM, Scikit-learn, PyTorch, Pandas, NumPy, CCXT, Optuna, MLflow.
- **Infrastructure (`infra/`, `docker-compose.yml`)**: MySQL 8, Redis, Nginx, Prometheus, Grafana, GitHub Actions CI/CD.

See [ARCHITECTURE.md](ARCHITECTURE.md) for the full system design, [TASKS.md](TASKS.md) for implementation progress, [LIVE_READINESS_CHECKLIST.md](LIVE_READINESS_CHECKLIST.md) for deployment verification, and [TRADING_RISK.md](TRADING_RISK.md) for financial risk controls.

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
