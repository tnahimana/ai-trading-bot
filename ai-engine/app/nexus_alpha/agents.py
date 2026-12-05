"""11 specialized structured AI agents and NexusAlphaOrchestrator for NEXUS ALPHA V4.0."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
from typing import Any, Dict, List, Optional
import uuid
import numpy as np
import pandas as pd

from app.agents.advisory import SentimentSanitizer
from app.brokers.adapters import InstrumentSpec, MarketType
from app.forex.multi_market_risk import (
    GlobalRiskManagementEngine,
    OpenPositionExposure,
    PortfolioCorrelationEngine,
)
from app.forex.regime_and_sizing import ForexPositionSizingEngine, ForexRegime
from app.forex.sessions_and_calendar import EconomicEvent, EconomicIntelligenceEngine, ForexSessionEngine
from app.forex.strategies import CurrencyStrengthCalculator, ForexSignal, build_default_forex_strategies
from app.nexus_alpha.schemas import AgentAssessment, NexusAlphaConfig, NexusAlphaDecision, SupportedAction
from app.nexus_alpha.scoring_and_breakers import (
    AlphaOpportunityScoreEngine,
    AlphaRegime,
    MarketRegimeIntelligenceEngine,
    MultiTimeframeIntelligenceEngine,
    PersistentCircuitBreakerManager,
    PositiveExpectancyFilter,
)


class CostEfficientLLMClient:
    """Budget-capped, cached, prompt-injection-safe LLM client with deterministic fallback."""

    def __init__(self, daily_budget_usd: float = 2.0, provider_available: bool = False) -> None:
        self.daily_budget_usd = daily_budget_usd
        self.provider_available = provider_available
        self.spent_today_usd = 0.0
        self.tokens_used_today = 0
        self._cache: Dict[str, str] = {}

    def summarize_context(self, cache_key: str, raw_text: str, est_cost_usd: float = 0.002) -> tuple[str, bool]:
        """Return sanitized analytical summary; falls back safely when provider unavailable or budget exceeded."""
        clean = SentimentSanitizer.sanitize(raw_text)
        if cache_key in self._cache:
            return self._cache[cache_key], True
        if not self.provider_available or (self.spent_today_usd + est_cost_usd) > self.daily_budget_usd:
            return clean[:240], False
        self.spent_today_usd = round(self.spent_today_usd + est_cost_usd, 6)
        self.tokens_used_today += max(50, len(clean) // 4)
        self._cache[cache_key] = clean[:240]
        return self._cache[cache_key], True


class MarketIntelligenceAgent:
    """1. Analyzes real-time prices, regimes, liquidity, and trading sessions."""

    def __init__(self) -> None:
        self.regime_engine = MarketRegimeIntelligenceEngine()
        self.session_engine = ForexSessionEngine()

    def assess(
        self,
        symbol: str,
        market: MarketType,
        df: pd.DataFrame,
        spread_bps: float,
        now_utc: datetime,
        news_driven: bool = False,
    ) -> AgentAssessment:
        low_liq = False
        session_name = "24/7_crypto"
        if market == MarketType.FOREX:
            sess = self.session_engine.evaluate(now_utc)
            session_name = sess.primary_session.value
            low_liq = (not sess.market_open) or sess.is_rollover

        regime, conf, reason = self.regime_engine.classify(
            df=df, spread_bps=spread_bps, news_driven=news_driven, low_liquidity=low_liq
        )
        bias = "bullish" if "bullish" in regime.value else ("bearish" if "bearish" in regime.value else "neutral")
        status = "blocked" if regime in {AlphaRegime.ABNORMAL_MARKET, AlphaRegime.LOW_LIQUIDITY, AlphaRegime.NEWS_DRIVEN} else "ok"
        return AgentAssessment(
            agent_name="MarketIntelligenceAgent",
            status=status,
            confidence=conf,
            bias=bias,
            summary=reason,
            metrics={"regime": regime.value, "session": session_name, "spread_bps": spread_bps},
        )


class TechnicalAnalysisAgent:
    """2. Evaluates technical indicators, support/resistance, and multi-timeframe confirmation."""

    def __init__(self) -> None:
        self.mtf = MultiTimeframeIntelligenceEngine()

    def assess(
        self,
        df: pd.DataFrame,
        timeframe_frames: Optional[Dict[str, pd.DataFrame]] = None,
        now_utc: Optional[datetime] = None,
    ) -> AgentAssessment:
        if df is None or len(df) < 30:
            return AgentAssessment(
                agent_name="TechnicalAnalysisAgent",
                status="stale",
                confidence=0.0,
                bias="neutral",
                summary="Insufficient bars for technical analysis",
            )
        close = df["close"].astype(float)
        ema20 = float(close.ewm(span=20, adjust=False).mean().iloc[-1])
        ema50 = float(close.ewm(span=50, adjust=False).mean().iloc[-1])
        price = float(close.iloc[-1])
        support = float(df["low"].astype(float).iloc[-24:].min())
        resistance = float(df["high"].astype(float).iloc[-24:].max())

        mtf_biases = self.mtf.evaluate(timeframe_frames or {"1h": df}, now_utc or datetime.now(timezone.utc))
        if price > ema20 > ema50:
            bias, conf = "bullish", 0.74
        elif price < ema20 < ema50:
            bias, conf = "bearish", 0.74
        else:
            bias, conf = "neutral", 0.50

        return AgentAssessment(
            agent_name="TechnicalAnalysisAgent",
            status="ok",
            confidence=conf,
            bias=bias,
            summary=f"Price {price:.5f} vs EMA20 {ema20:.5f}, EMA50 {ema50:.5f}",
            metrics={"support": support, "resistance": resistance, "mtf_biases": mtf_biases},
        )


class FundamentalAnalysisAgent:
    """3. Evaluates economic calendar blackouts, macro releases, and data staleness."""

    def __init__(self) -> None:
        self.cal = EconomicIntelligenceEngine()

    def assess(
        self,
        symbol: str,
        events: List[EconomicEvent],
        now_utc: datetime,
        last_calendar_sync_utc: Optional[datetime] = None,
    ) -> AgentAssessment:
        chk = self.cal.check_entry_allowed(symbol, events, now_utc=now_utc, last_calendar_sync_utc=last_calendar_sync_utc)
        return AgentAssessment(
            agent_name="FundamentalAnalysisAgent",
            status="ok" if chk.allowed else "blocked",
            confidence=0.85 if chk.allowed else 0.95,
            bias="neutral",
            summary=chk.reason,
            metrics={"allowed": chk.allowed, "blocking_event": chk.blocking_event},
        )


class SentimentIntelligenceAgent:
    """4. Sanitizes untrusted news/sentiment feeds and scores market sentiment."""

    def __init__(self, llm_client: Optional[CostEfficientLLMClient] = None) -> None:
        self.llm = llm_client or CostEfficientLLMClient()

    def assess(self, symbol: str, headlines: List[str], fear_greed_index: float = 50.0) -> AgentAssessment:
        joined = " | ".join(headlines[:5]) if headlines else "No major headlines"
        cache_key = hashlib.sha256(f"{symbol}:{joined}".encode("utf-8")).hexdigest()[:16]
        summary, used_cache_or_llm = self.llm.summarize_context(cache_key, joined)
        bias = "bullish" if fear_greed_index >= 58 else ("bearish" if fear_greed_index <= 42 else "neutral")
        return AgentAssessment(
            agent_name="SentimentIntelligenceAgent",
            status="ok",
            confidence=0.62 if headlines else 0.50,
            bias=bias,
            summary=summary,
            metrics={"fear_greed_index": fear_greed_index, "llm_or_cache": used_cache_or_llm},
        )


class QuantitativePredictionAgent:
    """5. Estimates calibrated profit probability, expected gross/net return, downside, and uncertainty."""

    @staticmethod
    def calibrate_probability(
        raw_confidence: float,
        historical_win_rate: Optional[float] = None,
        sample_size: int = 0,
    ) -> float:
        """Shrink raw model confidence toward empirical win rate using sample-size weighting."""
        clamped = max(0.35, min(0.78, raw_confidence))
        if historical_win_rate is None or sample_size <= 0:
            return round(clamped, 4)
        emp = max(0.25, min(0.80, historical_win_rate))
        w = min(0.65, sample_size / (sample_size + 20.0))
        return round((1.0 - w) * clamped + w * emp, 4)

    def predict(
        self,
        df: pd.DataFrame,
        signal_side: str,
        entry_price: float,
        stop_loss: float,
        take_profit: float,
        base_model_confidence: float = 0.62,
        historical_win_rate: Optional[float] = None,
        sample_size: int = 0,
    ) -> Dict[str, float]:
        risk_pct = abs(entry_price - stop_loss) / max(entry_price, 1e-9)
        reward_pct = abs(take_profit - entry_price) / max(entry_price, 1e-9)
        vol = float(df["close"].astype(float).pct_change().rolling(20, min_periods=2).std().iloc[-1] or 0.005)
        p_win = self.calibrate_probability(base_model_confidence, historical_win_rate, sample_size)
        p_sl = round(1.0 - p_win, 4)
        expected_gross = round((p_win * reward_pct) - (p_sl * risk_pct), 6)
        risk_adj_expectancy_r = round(expected_gross / max(risk_pct, 1e-9), 4)
        uncertainty = round(min(0.45, max(0.08, vol * 10.0)), 4)
        return {
            "calibrated_probability_of_profit": p_win,
            "expected_gross_return": expected_gross,
            "risk_adjusted_expectancy_r": risk_adj_expectancy_r,
            "estimated_downside": round(risk_pct, 6),
            "expected_volatility": round(vol, 6),
            "probability_sl": p_sl,
            "probability_tp": p_win,
            "prediction_uncertainty": uncertainty,
        }


class StrategySelectionAgent:
    """6. AdaptiveStrategySelectionEngine: maps regime + validated stats to eligible strategy."""

    def __init__(self, validated_strategies: Optional[set[str]] = None) -> None:
        self.validated_strategies = validated_strategies or {"fx_swing", "fx_mean_reversion", "breakout"}
        self.fx_strategies = {s.name: s for s in build_default_forex_strategies()}

    def select(
        self,
        symbol: str,
        market: MarketType,
        df: pd.DataFrame,
        alpha_regime: AlphaRegime,
        currency_strengths: Optional[Dict[str, float]] = None,
    ) -> tuple[Optional[str], Optional[ForexSignal], str]:
        if alpha_regime in {
            AlphaRegime.ABNORMAL_MARKET,
            AlphaRegime.LOW_LIQUIDITY,
            AlphaRegime.NEWS_DRIVEN,
            AlphaRegime.UNCERTAIN,
        }:
            return None, None, f"No-trading baseline active for regime {alpha_regime.value}"

        if market == MarketType.FOREX:
            regime_map = {
                AlphaRegime.STRONG_BULLISH_TREND: ForexRegime.STRONG_BULL,
                AlphaRegime.WEAK_BULLISH_TREND: ForexRegime.WEAK_BULL,
                AlphaRegime.STRONG_BEARISH_TREND: ForexRegime.STRONG_BEAR,
                AlphaRegime.WEAK_BEARISH_TREND: ForexRegime.WEAK_BEAR,
                AlphaRegime.SIDEWAYS_CONSOLIDATION: ForexRegime.SIDEWAYS,
                AlphaRegime.VOLATILITY_COMPRESSION: ForexRegime.LOW_VOLATILITY,
                AlphaRegime.HIGH_VOLATILITY_EXPANSION: ForexRegime.HIGH_VOLATILITY,
            }
            fx_reg = regime_map.get(alpha_regime, ForexRegime.UNCERTAIN)
            for name in ("fx_swing", "fx_mean_reversion", "fx_trend_following", "fx_pullback"):
                if name not in self.validated_strategies:
                    continue
                strat = self.fx_strategies.get(name)
                if strat:
                    sig = strat.generate_signal(symbol, df, fx_reg, currency_strengths=currency_strengths)
                    if sig is not None:
                        return name, sig, f"Selected validated Forex strategy {name}"
            return None, None, "No validated Forex strategy triggered setup"

        # Crypto spot baseline selection
        if "breakout" in self.validated_strategies and alpha_regime in {
            AlphaRegime.STRONG_BULLISH_TREND,
            AlphaRegime.WEAK_BULLISH_TREND,
            AlphaRegime.HIGH_VOLATILITY_EXPANSION,
        }:
            close = df["close"].astype(float)
            high_20 = float(df["high"].astype(float).iloc[-21:-1].max())
            price = float(close.iloc[-1])
            atr = float((df["high"].astype(float) - df["low"].astype(float)).rolling(14, min_periods=1).mean().iloc[-1])
            if price > high_20 and atr > 0:
                sig = ForexSignal(
                    symbol=symbol,
                    strategy="breakout",
                    side="buy",
                    confidence=0.68,
                    entry_price=price,
                    stop_loss=round(price - 1.5 * atr, 2),
                    take_profit=round(price + 3.0 * atr, 2),
                    regime=alpha_regime.value,
                    reason="Crypto spot 20-bar breakout above resistance",
                )
                return "breakout", sig, "Selected validated Crypto strategy breakout"
        return None, None, "No validated Crypto strategy triggered setup"


class OpportunityDiscoveryAgent:
    """7. Scans eligible Forex + Crypto instruments and ranks setups without chasing spikes."""

    @staticmethod
    def scan(
        instruments: List[InstrumentSpec],
        frames: Dict[str, pd.DataFrame],
    ) -> List[str]:
        eligible: List[str] = []
        for spec in instruments:
            df = frames.get(spec.symbol)
            if df is not None and len(df) >= 60:
                eligible.append(spec.symbol)
        return eligible


class TradeTimingAgent:
    """8. AlphaEntryTimingEngine: prevents chasing spikes and validates spread/RR."""

    @staticmethod
    def evaluate(
        df: pd.DataFrame,
        signal: ForexSignal,
        spread_bps: float,
        max_spread_bps: float = 12.0,
    ) -> AgentAssessment:
        if spread_bps > max_spread_bps:
            return AgentAssessment(
                agent_name="TradeTimingAgent",
                status="blocked",
                confidence=0.90,
                bias="neutral",
                summary=f"Spread {spread_bps:.1f} bps exceeds timing limit",
            )
        close = df["close"].astype(float)
        ema20 = float(close.ewm(span=20, adjust=False).mean().iloc[-1])
        dist_pct = abs(signal.entry_price - ema20) / max(ema20, 1e-9)
        if dist_pct > 0.035:
            return AgentAssessment(
                agent_name="TradeTimingAgent",
                status="warning",
                confidence=0.75,
                bias="neutral",
                summary=f"Price extended {dist_pct*100:.2f}% from EMA20; waiting for pullback",
                metrics={"timing": "WAIT", "dist_ema20_pct": dist_pct},
            )
        return AgentAssessment(
            agent_name="TradeTimingAgent",
            status="ok",
            confidence=0.80,
            bias="bullish" if signal.side == "buy" else "bearish",
            summary="Immediate entry timing validated within EMA20 envelope",
            metrics={"timing": "IMMEDIATE", "dist_ema20_pct": dist_pct},
        )


class PortfolioIntelligenceAgent:
    """9. Evaluates available capital, correlation, and currency concentration."""

    def __init__(self) -> None:
        self.corr = PortfolioCorrelationEngine()

    def assess(
        self,
        candidate: OpenPositionExposure,
        open_positions: List[OpenPositionExposure],
        total_equity_usd: float,
    ) -> AgentAssessment:
        ok, reason = self.corr.check_new_position(candidate, open_positions, total_equity_usd)
        return AgentAssessment(
            agent_name="PortfolioIntelligenceAgent",
            status="ok" if ok else "blocked",
            confidence=0.90,
            bias="neutral",
            summary=reason,
            metrics={"approved": ok},
        )


class RiskIntelligenceAgent:
    """10. Interfaces with deterministic GlobalRiskManagementEngine."""

    def __init__(self, risk_engine: GlobalRiskManagementEngine) -> None:
        self.risk_engine = risk_engine

    def assess(
        self,
        candidate: OpenPositionExposure,
        open_positions: List[OpenPositionExposure],
        market_equity_usd: float,
        daily_loss_pct: float = 0.0,
        weekly_loss_pct: float = 0.0,
        drawdown_pct: float = 0.0,
    ) -> AgentAssessment:
        dec = self.risk_engine.evaluate_trade(
            candidate=candidate,
            open_positions=open_positions,
            market_equity_usd=market_equity_usd,
            daily_loss_pct=daily_loss_pct,
            weekly_loss_pct=weekly_loss_pct,
            drawdown_pct=drawdown_pct,
            is_live_order=False,
        )
        return AgentAssessment(
            agent_name="RiskIntelligenceAgent",
            status="ok" if dec.approved else "blocked",
            confidence=0.95,
            bias="neutral",
            summary=dec.reason,
            metrics={"approved": dec.approved, "risk_pct": dec.adjusted_risk_pct},
        )


class PerformanceLearningAgent:
    """11. AlphaLearningEngine: analyzes completed trades & shadow missed opportunities."""

    @staticmethod
    def analyze_completed_trade(
        expected_net_usd: float,
        realized_net_usd: float,
        costs_usd: float,
        mfe_usd: float,
        mae_usd: float,
    ) -> Dict[str, Any]:
        prediction_error = round(realized_net_usd - expected_net_usd, 2)
        return {
            "expected_net_usd": round(expected_net_usd, 2),
            "realized_net_usd": round(realized_net_usd, 2),
            "prediction_error_usd": prediction_error,
            "costs_usd": round(costs_usd, 2),
            "mfe_usd": round(mfe_usd, 2),
            "mae_usd": round(mae_usd, 2),
            "recommendation": "Research adjustment" if prediction_error < -2.0 else "Within expected variance",
            "auto_deploy_allowed": False,
        }


class NexusAlphaOrchestrator:
    """Coordinates all 11 specialized agents using policy-based consensus (never majority vote)."""

    def __init__(
        self,
        config: Optional[NexusAlphaConfig] = None,
        circuit_breakers: Optional[PersistentCircuitBreakerManager] = None,
    ) -> None:
        self.config = config or NexusAlphaConfig()
        self.breakers = circuit_breakers or PersistentCircuitBreakerManager()
        self.market_agent = MarketIntelligenceAgent()
        self.tech_agent = TechnicalAnalysisAgent()
        self.fund_agent = FundamentalAnalysisAgent()
        self.sent_agent = SentimentIntelligenceAgent(CostEfficientLLMClient(self.config.daily_llm_budget_usd))
        self.quant_agent = QuantitativePredictionAgent()
        self.strategy_agent = StrategySelectionAgent()
        self.timing_agent = TradeTimingAgent()
        self.portfolio_agent = PortfolioIntelligenceAgent()
        self.risk_engine = GlobalRiskManagementEngine(
            max_total_positions=self.config.max_forex_positions + self.config.max_crypto_positions,
            max_forex_positions=self.config.max_forex_positions,
            max_crypto_positions=self.config.max_crypto_positions,
            default_risk_pct=self.config.risk_per_trade_percent,
            max_risk_pct=self.config.max_risk_per_trade_percent,
            max_daily_loss_pct=self.config.max_daily_loss_percent,
            max_weekly_loss_pct=self.config.max_weekly_loss_percent,
            max_drawdown_pct=self.config.max_drawdown_percent,
            max_effective_leverage=self.config.max_effective_leverage,
            global_live_trading_enabled=self.config.global_live_trading_enabled,
            forex_live_trading_enabled=self.config.forex_live_trading_enabled,
            crypto_live_trading_enabled=self.config.crypto_live_trading_enabled,
        )
        self.risk_agent = RiskIntelligenceAgent(self.risk_engine)
        self.sizer = ForexPositionSizingEngine()

    def evaluate_instrument(
        self,
        spec: InstrumentSpec,
        df: pd.DataFrame,
        market_equity_usd: float,
        total_equity_usd: float,
        open_positions: List[OpenPositionExposure],
        events: Optional[List[EconomicEvent]] = None,
        headlines: Optional[List[str]] = None,
        spread_bps: float = 1.5,
        quote_to_usd_rate: float = 1.0,
        now_utc: Optional[datetime] = None,
        currency_strengths: Optional[Dict[str, float]] = None,
    ) -> NexusAlphaDecision:
        now = now_utc or datetime.now(timezone.utc)
        exp = now + timedelta(minutes=15)
        last_px = Decimal(str(round(float(df["close"].iloc[-1]), spec.price_precision)))

        def _hold_or_reject(action: SupportedAction, reason: str, regime_str: str = "uncertain", conflicts: Optional[List[str]] = None) -> NexusAlphaDecision:
            return NexusAlphaDecision(
                decision_id=str(uuid.uuid4()),
                instrument=spec.symbol,
                market_type=spec.market,
                broker="paper_sim",
                strategy_identifier="none",
                trading_direction=action,
                decision_timestamp=now,
                market_regime=regime_str,
                current_market_price=last_px,
                proposed_entry_price=last_px,
                proposed_stop_loss=last_px,
                proposed_take_profit=last_px,
                opportunity_score=0.0,
                calibrated_probability_of_profit=0.0,
                expected_gross_return=Decimal("0"),
                estimated_trading_costs=Decimal("0"),
                expected_net_return=Decimal("0"),
                estimated_downside=Decimal("0"),
                prediction_uncertainty=1.0,
                position_size_proposal=Decimal("0"),
                signal_expiration_timestamp=exp,
                supporting_evidence=[],
                conflicting_evidence=conflicts or [reason],
                decision_explanation=reason,
                risk_approved=False,
            )

        fund = self.fund_agent.assess(spec.symbol, events or [], now)
        mkt = self.market_agent.assess(spec.symbol, spec.market, df, spread_bps, now, news_driven=(fund.status == "blocked"))
        regime_val = str(mkt.metrics.get("regime", "uncertain"))

        if fund.status == "blocked":
            return _hold_or_reject(SupportedAction.HOLD, fund.summary, regime_val)
        if mkt.status == "blocked":
            return _hold_or_reject(SupportedAction.HOLD, mkt.summary, regime_val)

        tech = self.tech_agent.assess(df, now_utc=now)
        sent = self.sent_agent.assess(spec.symbol, headlines or [])

        alpha_regime = AlphaRegime(regime_val)
        strat_name, signal, strat_reason = self.strategy_agent.select(
            spec.symbol, spec.market, df, alpha_regime, currency_strengths=currency_strengths
        )
        if signal is None or strat_name is None:
            return _hold_or_reject(SupportedAction.HOLD, strat_reason, regime_val)

        breaker_ok, breaker_reason = self.breakers.can_trade_strategy(strat_name, now)
        if not breaker_ok:
            return _hold_or_reject(SupportedAction.REJECT, breaker_reason, regime_val)

        # Conflict check: do not trade against strong technical bias
        sig_bias = "bullish" if signal.side == "buy" else "bearish"
        if tech.bias != "neutral" and tech.bias != sig_bias:
            return _hold_or_reject(
                SupportedAction.WAIT,
                f"Material conflict: strategy {strat_name} ({sig_bias}) vs TechnicalAnalysisAgent ({tech.bias})",
                regime_val,
                conflicts=[f"Technical bias is {tech.bias}"],
            )

        timing = self.timing_agent.evaluate(df, signal, spread_bps)
        if timing.status != "ok":
            action = SupportedAction.WAIT if timing.metrics.get("timing") == "WAIT" else SupportedAction.REJECT
            return _hold_or_reject(action, timing.summary, regime_val)

        pred = self.quant_agent.predict(df, signal.side, signal.entry_price, signal.stop_loss, signal.take_profit, signal.confidence)
        # Volatility-normalized expected return in R-multiples so FX and Crypto rank comparably
        risk_adj_norm = min(1.0, max(0.0, pred["risk_adjusted_expectancy_r"] / 1.25))
        opp_score = AlphaOpportunityScoreEngine.score(
            expected_return_norm=risk_adj_norm,
            regime_compatibility=mkt.confidence,
            trend_momentum=tech.confidence,
            entry_timing=timing.confidence,
            fundamental_sentiment=sent.confidence,
            liquidity_execution=max(0.0, 1.0 - (spread_bps / 20.0)),
            strategy_reliability=signal.confidence,
        )
        if opp_score < self.config.experimental_entry_score:
            return _hold_or_reject(
                SupportedAction.HOLD,
                f"Opportunity score {opp_score:.1f} below threshold {self.config.experimental_entry_score:.1f}",
                regime_val,
            )

        # Size position deterministically
        if spec.market == MarketType.FOREX:
            sizing = self.sizer.calculate(
                spec=spec,
                account_equity_usd=Decimal(str(market_equity_usd)),
                risk_pct=Decimal(str(self.config.risk_per_trade_percent / 100.0)),
                entry_price=Decimal(str(round(signal.entry_price, spec.price_precision))),
                stop_loss_price=Decimal(str(round(signal.stop_loss, spec.price_precision))),
                quote_to_usd_rate=Decimal(str(quote_to_usd_rate)),
                max_leverage=Decimal(str(self.config.max_effective_leverage)),
            )
            if not sizing.approved:
                return _hold_or_reject(SupportedAction.REJECT, sizing.reason, regime_val)
            qty = sizing.units
            notional_usd = float(qty * Decimal(str(signal.entry_price)) * Decimal(str(quote_to_usd_rate)))
        else:
            risk_usd = market_equity_usd * (self.config.risk_per_trade_percent / 100.0)
            stop_dist = abs(signal.entry_price - signal.stop_loss)
            raw_qty = min(risk_usd / max(stop_dist, 1e-9), (market_equity_usd * self.config.max_effective_leverage) / max(signal.entry_price, 1e-9))
            qty = Decimal(str(round(raw_qty, spec.qty_precision)))
            notional_usd = float(qty) * signal.entry_price

        est_costs_usd = round(notional_usd * ((float(spec.commission_bps) * 2.0 + spread_bps) / 10000.0), 4)
        avg_win_usd = notional_usd * (abs(signal.take_profit - signal.entry_price) / max(signal.entry_price, 1e-9))
        avg_loss_usd = notional_usd * (abs(signal.entry_price - signal.stop_loss) / max(signal.entry_price, 1e-9))
        exp_eval = PositiveExpectancyFilter.evaluate(
            win_probability=pred["calibrated_probability_of_profit"],
            avg_gross_win_usd=avg_win_usd,
            avg_gross_loss_usd=avg_loss_usd,
            estimated_total_costs_usd=est_costs_usd,
            uncertainty=pred["prediction_uncertainty"],
        )
        if self.config.positive_expectancy_required and not exp_eval.approved:
            return _hold_or_reject(SupportedAction.REJECT, exp_eval.reason, regime_val)

        cand = OpenPositionExposure(
            symbol=spec.symbol,
            market=spec.market,
            side=signal.side,
            notional_usd=notional_usd,
            risk_usd=avg_loss_usd,
            strategy=strat_name,
        )
        port_assess = self.portfolio_agent.assess(cand, open_positions, total_equity_usd)
        if port_assess.status == "blocked":
            return _hold_or_reject(SupportedAction.REJECT, port_assess.summary, regime_val)

        risk_assess = self.risk_agent.assess(cand, open_positions, market_equity_usd)
        if risk_assess.status == "blocked":
            return _hold_or_reject(SupportedAction.REJECT, risk_assess.summary, regime_val)

        action = SupportedAction.OPEN_LONG if (spec.market == MarketType.FOREX and signal.side == "buy") else (
            SupportedAction.OPEN_SHORT if (spec.market == MarketType.FOREX and signal.side == "sell") else SupportedAction.BUY
        )
        return NexusAlphaDecision(
            decision_id=str(uuid.uuid4()),
            instrument=spec.symbol,
            market_type=spec.market,
            broker="paper_sim",
            strategy_identifier=strat_name,
            trading_direction=action,
            decision_timestamp=now,
            market_regime=regime_val,
            current_market_price=last_px,
            proposed_entry_price=Decimal(str(round(signal.entry_price, spec.price_precision))),
            proposed_stop_loss=Decimal(str(round(signal.stop_loss, spec.price_precision))),
            proposed_take_profit=Decimal(str(round(signal.take_profit, spec.price_precision))),
            opportunity_score=opp_score,
            calibrated_probability_of_profit=pred["calibrated_probability_of_profit"],
            expected_gross_return=Decimal(str(pred["expected_gross_return"])),
            estimated_trading_costs=Decimal(str(est_costs_usd)),
            expected_net_return=Decimal(str(exp_eval.expected_net_profit_usd)),
            estimated_downside=Decimal(str(pred["estimated_downside"])),
            prediction_uncertainty=pred["prediction_uncertainty"],
            position_size_proposal=qty,
            signal_expiration_timestamp=exp,
            supporting_evidence=[mkt.summary, tech.summary, strat_reason, exp_eval.reason],
            conflicting_evidence=[],
            decision_explanation=f"Approved {action.value} on {spec.symbol} via {strat_name}",
            risk_approved=True,
        )
