from decimal import Decimal
from enum import Enum
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class TradingMode(str, Enum):
    BACKTESTING = "backtesting"
    PAPER = "paper"
    TESTNET = "testnet"
    LIVE = "live"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Nexus AI Trading Engine"
    app_env: str = "local"
    debug: bool = False

    # Safety-first defaults: live trading is strictly disabled by default
    trading_mode: TradingMode = TradingMode.PAPER
    live_trading_enabled: bool = False

    # Database & Redis
    db_host: str = "127.0.0.1"
    db_port: int = 3306
    db_database: str = "nexus_trader"
    db_username: str = "nexus"
    db_password: str = ""
    redis_host: str = "127.0.0.1"
    redis_port: int = 6379

    # Internal authentication
    internal_api_token: str = Field(default="dev-internal-token-change-in-prod")
    internal_hmac_secret: str = Field(default="dev-hmac-secret-change-in-prod")

    # Conservative deterministic risk defaults (cannot be overridden by AI)
    default_risk_per_trade_pct: Decimal = Decimal("0.005")   # 0.5%
    max_risk_per_trade_pct: Decimal = Decimal("0.010")       # 1.0%
    max_daily_loss_pct: Decimal = Decimal("0.020")           # 2.0%
    max_weekly_loss_pct: Decimal = Decimal("0.050")          # 5.0%
    max_portfolio_drawdown_pct: Decimal = Decimal("0.100")   # 10.0%
    max_simultaneous_positions: int = 3
    max_asset_allocation_pct: Decimal = Decimal("0.200")     # 20.0%
    min_reward_to_risk_ratio: Decimal = Decimal("2.0")       # 2:1

    @property
    def is_live_allowed(self) -> bool:
        return self.trading_mode == TradingMode.LIVE and self.live_trading_enabled is True


settings = Settings()
