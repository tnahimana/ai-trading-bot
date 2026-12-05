# AI Agent Decision Schema (`NexusAlphaDecision`)

Defined in `ai-engine/app/nexus_alpha/schemas.py` with strict Pydantic validation:
- **Identifiers & Metadata**: `decision_id`, `instrument`, `market_type`, `broker`, `strategy_identifier`, `strategy_version`, `model_version`, `decision_timestamp`, `signal_expiration_timestamp`.
- **Pricing & Risk**: `trading_direction` (`BUY`, `SELL`, `OPEN_LONG`, `OPEN_SHORT`, `CLOSE_POSITION`, `WAIT`, `HOLD`, `REJECT`), `market_regime`, `current_market_price`, `proposed_entry_price`, `proposed_stop_loss`, `proposed_take_profit`, `expected_holding_duration_minutes`, `position_size_proposal`, `risk_approved`.
- **Quantitative & Expectancy**: `opportunity_score` (`0-100`), `calibrated_probability_of_profit` (`0-1`), `expected_gross_return`, `estimated_trading_costs`, `expected_net_return`, `estimated_downside`, `prediction_uncertainty` (`0-1`).
- **Evidence & Safety Invariants**: `supporting_evidence`, `conflicting_evidence`, `decision_explanation`. Rejects expired timestamps, invalid SL/TP ordering, and naked shorts on Binance Spot (`MarketType.CRYPTO` + `SELL`/`OPEN_SHORT`).
