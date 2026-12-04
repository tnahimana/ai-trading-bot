<?php

namespace App\Livewire;

use App\Enums\UserRole;
use App\Services\CredentialVault;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Str;
use Livewire\Attributes\Layout;
use Livewire\Attributes\Title;
use Livewire\Component;

#[Layout('components.layouts.app')]
#[Title('Backtesting Laboratory')]
class BacktestingLab extends Component
{
    public int $strategyId = 1;
    public int $pairId = 1;
    public string $timeframe = '1h';
    public int $lookbackCandles = 500;
    public string $initialCapital = '10000';
    public string $slippageBps = '5.0';
    public int $shortDurationMinutes = 60;
    public string $shortSlPct = '0.8';
    public string $shortTpPct = '2.0';
    public string $statusMessage = '';
    public bool $statusError = false;

    public function launchBacktest(): void
    {
        $user = auth()->user();
        if (! $user || ! $user->hasRole(UserRole::ADMIN, UserRole::TRADER)) {
            abort(403, 'Unauthorized to launch backtests.');
        }

        $strategy = DB::table('strategies')->where('id', $this->strategyId)->first();
        $pair = DB::table('trading_pairs')->where('id', $this->pairId)->first();
        if (! $strategy || ! $pair) {
            $this->statusError = true;
            $this->statusMessage = 'Invalid strategy or trading pair.';
            return;
        }

        $lookback = max(80, min(5000, $this->lookbackCandles));
        $candleRows = DB::table('market_candles')
            ->where('trading_pair_id', $pair->id)
            ->where('timeframe', $this->timeframe)
            ->orderByDesc('open_time')
            ->limit($lookback)
            ->get(['open_time', 'open', 'high', 'low', 'close', 'volume'])
            ->reverse()
            ->values();

        $candles = $candleRows
            ->map(static fn ($c) => [
                'open' => (float) $c->open,
                'high' => (float) $c->high,
                'low' => (float) $c->low,
                'close' => (float) $c->close,
                'volume' => (float) $c->volume,
            ])
            ->all();

        if (count($candles) < 80) {
            $this->statusError = true;
            $this->statusMessage = 'Insufficient ingested candles for this pair/timeframe (need at least 80).';
            return;
        }

        $startDate = $candleRows->first()->open_time ?? now();
        $endDate = $candleRows->last()->open_time ?? now();

        $baseUrl = rtrim((string) config('services.ai_engine.url', 'http://127.0.0.1:8001'), '/');
        $token = (string) config('services.ai_engine.token', '');

        $response = Http::timeout(30)
            ->withHeaders(['X-Internal-Token' => $token, 'Accept' => 'application/json'])
            ->post("{$baseUrl}/internal/v1/backtest/run", [
                'symbol' => $pair->symbol,
                'strategy_code' => $strategy->code,
                'initial_capital' => $this->initialCapital,
                'fee_rate' => '0.001',
                'slippage_bps' => $this->slippageBps,
                'candles' => $candles,
            ]);

        if (! $response->successful()) {
            $this->statusError = true;
            $this->statusMessage = 'AI Engine backtest request failed: HTTP ' . $response->status();
            return;
        }

        $data = $response->json();
        $now = now();
        $runId = DB::table('backtest_runs')->insertGetId([
            'user_id' => $user->id,
            'strategy_id' => $strategy->id,
            'trading_pair_id' => $pair->id,
            'timeframe' => $this->timeframe,
            'start_date' => $startDate,
            'end_date' => $endDate,
            'initial_capital' => (float) $this->initialCapital,
            'fee_rate' => 0.001,
            'slippage_bps' => (float) $this->slippageBps,
            'status' => 'completed',
            'created_at' => $now,
            'updated_at' => $now,
        ]);

        DB::table('backtest_results')->insert([
            'backtest_run_id' => $runId,
            'gross_profit' => (float) ($data['net_profit'] ?? 0),
            'net_profit' => (float) ($data['net_profit'] ?? 0),
            'roi_pct' => (float) ($data['roi_pct'] ?? 0),
            'annualized_return_pct' => 0,
            'max_drawdown_pct' => (float) ($data['max_drawdown_pct'] ?? 0),
            'sharpe_ratio' => (float) ($data['sharpe_ratio'] ?? 0),
            'sortino_ratio' => 0,
            'calmar_ratio' => 0,
            'profit_factor' => (float) ($data['profit_factor'] ?? 0),
            'win_rate_pct' => 0,
            'total_trades' => (int) ($data['total_trades'] ?? 0),
            'total_fees' => 0,
            'passed_validation' => (bool) ($data['passed_validation'] ?? false),
            'created_at' => $now,
            'updated_at' => $now,
        ]);

        $this->statusError = false;
        $this->statusMessage = "Backtest #{$runId} completed ({$pair->symbol} / {$strategy->name}).";
    }

    public function createShortTermTrade(int $runId, CredentialVault $vault): void
    {
        $user = auth()->user();
        if (! $user || ! $user->hasRole(UserRole::ADMIN, UserRole::TRADER)) {
            abort(403, 'Unauthorized to create trades.');
        }

        $risk = DB::table('risk_settings')->where('is_active', true)->first();
        if ($risk && (bool) $risk->emergency_stop_active) {
            $this->statusError = true;
            $this->statusMessage = 'Rejected: Emergency Stop is active.';
            return;
        }

        $run = DB::table('backtest_runs')
            ->join('strategies', 'backtest_runs.strategy_id', '=', 'strategies.id')
            ->join('trading_pairs', 'backtest_runs.trading_pair_id', '=', 'trading_pairs.id')
            ->where('backtest_runs.id', $runId)
            ->select('backtest_runs.*', 'strategies.code as strategy_code', 'trading_pairs.symbol')
            ->first();

        if (! $run) {
            $this->statusError = true;
            $this->statusMessage = 'Backtest run not found.';
            return;
        }

        $tradingMode = DB::table('bot_settings')->where('setting_key', 'trading_mode')->value('setting_value') ?? 'paper';
        if ($tradingMode === 'live') {
            $this->statusError = true;
            $this->statusMessage = 'Live trading is locked. Short-term trades from backtests run in paper or testnet mode only.';
            return;
        }

        $latestCandle = DB::table('market_candles')
            ->where('trading_pair_id', $run->trading_pair_id)
            ->orderByDesc('open_time')
            ->first();

        if (! $latestCandle) {
            $this->statusError = true;
            $this->statusMessage = "No market price available for {$run->symbol}.";
            return;
        }

        $entryPrice = (float) $latestCandle->close;
        $slPct = max(0.2, (float) $this->shortSlPct) / 100.0;
        $tpPct = max(0.4, (float) $this->shortTpPct) / 100.0;
        $stopLossPrice = round($entryPrice * (1.0 - $slPct), 8);
        $takeProfitPrice = round($entryPrice * (1.0 + $tpPct), 8);

        $realizedPnl = (float) DB::table('trades')->where('trading_mode', $tradingMode)->sum('net_pnl');
        $openPosRows = DB::table('positions')
            ->join('trading_pairs', 'positions.trading_pair_id', '=', 'trading_pairs.id')
            ->where('positions.trading_mode', $tradingMode)
            ->where('positions.status', 'open')
            ->select('trading_pairs.symbol', 'positions.quantity', 'positions.current_price', 'positions.entry_price', 'positions.unrealized_pnl')
            ->get();

        $allocatedUsdt = 0.0;
        $unrealizedPnl = 0.0;
        $openSymbols = [];
        foreach ($openPosRows as $pos) {
            $openSymbols[] = $pos->symbol;
            $px = (float) ($pos->current_price ?? $pos->entry_price);
            $allocatedUsdt += (float) $pos->quantity * $px;
            $unrealizedPnl += (float) ($pos->unrealized_pnl ?? 0);
        }

        $totalEquityVal = 10000.0 + $realizedPnl + $unrealizedPnl;
        $availableVal = max(0.0, $totalEquityVal - $allocatedUsdt);
        $totalEquity = (string) round($totalEquityVal, 8);
        $availableBalance = (string) round($availableVal, 8);

        $baseUrl = rtrim((string) config('services.ai_engine.url', 'http://127.0.0.1:8001'), '/');
        $token = (string) config('services.ai_engine.token', '');
        $idempotencyKey = (string) Str::uuid();

        $response = Http::timeout(10)
            ->withHeaders(['X-Internal-Token' => $token, 'Accept' => 'application/json'])
            ->post("{$baseUrl}/internal/v1/risk/evaluate", [
                'symbol' => $run->symbol,
                'entry_price' => (string) $entryPrice,
                'stop_loss_price' => (string) $stopLossPrice,
                'take_profit_price' => (string) $takeProfitPrice,
                'total_equity_usdt' => $totalEquity,
                'available_balance_usdt' => $availableBalance,
                'peak_equity_usdt' => $totalEquity,
                'open_positions_symbols' => $openSymbols,
                'emergency_stop_active' => false,
            ]);

        if (! $response->successful()) {
            $this->statusError = true;
            $this->statusMessage = 'AI Engine risk check failed: HTTP ' . $response->status();
            return;
        }

        $data = $response->json();
        if (! ($data['approved'] ?? false)) {
            $this->statusError = true;
            $this->statusMessage = 'Risk Engine Rejected: ' . ($data['reason'] ?? 'Policy violation');
            return;
        }

        $now = now();
        $qty = (string) ($data['position_qty'] ?? '0');
        $account = DB::table('exchange_accounts')->where('is_active', true)->orderBy('id')->first();

        $signalId = DB::table('trading_signals')->insertGetId([
            'idempotency_key' => $idempotencyKey,
            'trading_pair_id' => $run->trading_pair_id,
            'strategy_id' => $run->strategy_id,
            'trading_mode' => $tradingMode,
            'signal' => 'BUY',
            'market_regime' => 'short_term_backtest',
            'confidence' => '0.750000',
            'expected_net_return' => (string) $tpPct,
            'estimated_downside_risk' => (string) $slPct,
            'entry_price' => (string) $entryPrice,
            'stop_loss_price' => (string) $stopLossPrice,
            'take_profit_price' => (string) $takeProfitPrice,
            'suggested_position_size' => $qty,
            'technical_indicators' => json_encode(['backtest_run_id' => $runId, 'duration_minutes' => $this->shortDurationMinutes]),
            'explanation' => "Short-term ({$this->shortDurationMinutes}m) BUY launched from Backtest #{$runId}.",
            'status' => 'executed',
            'expires_at' => $now->copy()->addMinutes($this->shortDurationMinutes),
            'created_at' => $now,
            'updated_at' => $now,
        ]);

        if ($account) {
            $orderId = 'short-' . substr($idempotencyKey, 0, 12);
            DB::table('trade_orders')->insert([
                'client_order_id' => $idempotencyKey,
                'exchange_order_id' => $orderId,
                'exchange_account_id' => $account->id,
                'trading_pair_id' => $run->trading_pair_id,
                'trading_signal_id' => $signalId,
                'trading_mode' => $tradingMode,
                'side' => 'BUY',
                'order_type' => 'MARKET',
                'status' => 'filled',
                'requested_qty' => $qty,
                'filled_qty' => $qty,
                'avg_fill_price' => (string) $entryPrice,
                'submitted_at' => $now,
                'reconciled_at' => $now,
                'created_at' => $now,
                'updated_at' => $now,
            ]);

            DB::table('positions')->insert([
                'exchange_account_id' => $account->id,
                'trading_pair_id' => $run->trading_pair_id,
                'strategy_id' => $run->strategy_id,
                'trading_mode' => $tradingMode,
                'status' => 'open',
                'quantity' => $qty,
                'entry_price' => (string) $entryPrice,
                'current_price' => (string) $entryPrice,
                'stop_loss_price' => (string) $stopLossPrice,
                'take_profit_price' => (string) $takeProfitPrice,
                'opened_at' => $now,
                'created_at' => $now,
                'updated_at' => $now,
            ]);
        }

        $this->statusError = false;
        $this->statusMessage = "Short-term ({$this->shortDurationMinutes}m) BUY opened for {$run->symbol}: {$qty} @ \${$entryPrice} (SL \${$stopLossPrice} / TP \${$takeProfitPrice}).";
    }

    public function render()
    {
        $strategies = DB::table('strategies')->where('is_enabled', true)->orderBy('id')->get();
        if ($strategies->isEmpty()) {
            $strategies = DB::table('strategies')->orderBy('id')->get();
        }
        $pairs = DB::table('trading_pairs')->where('is_active', true)->orderBy('symbol')->get();

        $runs = DB::table('backtest_runs')
            ->join('strategies', 'backtest_runs.strategy_id', '=', 'strategies.id')
            ->join('trading_pairs', 'backtest_runs.trading_pair_id', '=', 'trading_pairs.id')
            ->leftJoin('backtest_results', 'backtest_runs.id', '=', 'backtest_results.backtest_run_id')
            ->orderByDesc('backtest_runs.created_at')
            ->limit(20)
            ->select(
                'backtest_runs.*',
                'strategies.name as strategy_name',
                'trading_pairs.symbol',
                'backtest_results.net_profit',
                'backtest_results.roi_pct',
                'backtest_results.sharpe_ratio',
                'backtest_results.max_drawdown_pct',
                'backtest_results.profit_factor',
                'backtest_results.total_trades',
                'backtest_results.passed_validation'
            )
            ->get();

        return view('livewire.backtesting-lab', [
            'strategies' => $strategies,
            'pairs' => $pairs,
            'runs' => $runs,
        ]);
    }
}
