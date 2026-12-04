<?php

namespace App\Livewire;

use App\Enums\UserRole;
use App\Services\CredentialVault;
use App\Services\PositionTerminationService;
use Carbon\Carbon;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Str;
use Livewire\Attributes\Layout;
use Livewire\Attributes\Title;
use Livewire\Component;

#[Layout('components.layouts.app')]
#[Title('Live Trading Terminal')]
class TradingTerminal extends Component
{
    public string $selectedSymbol = 'BTC/USDT';
    public string $timeframe = '1h';
    public string $strategyCode = 'trend_following';
    public string $stopLossPct = '1.5';
    public string $takeProfitPct = '3.5';
    public string $tradeFeedback = '';
    public bool $tradeError = false;

    public function terminatePosition(int $positionId, PositionTerminationService $terminator): void
    {
        $user = auth()->user();
        if (! $user || ! $user->hasRole(UserRole::ADMIN, UserRole::TRADER)) {
            abort(403, 'Unauthorized to terminate trades.');
        }

        $res = $terminator->terminate($positionId, $user);
        $this->tradeError = ! $res['ok'];
        $this->tradeFeedback = $res['message'];
    }

    public function initiateTrade(CredentialVault $vault): void
    {
        $user = auth()->user();
        if (! $user || ! $user->hasRole(UserRole::ADMIN, UserRole::TRADER)) {
            abort(403, 'Unauthorized to initiate trades.');
        }

        $risk = DB::table('risk_settings')->where('is_active', true)->first();
        if ($risk && (bool) $risk->emergency_stop_active) {
            $this->tradeError = true;
            $this->tradeFeedback = 'Rejected: Emergency Stop is active. Clear Emergency Stop in Risk Management Center first.';
            return;
        }

        $pair = DB::table('trading_pairs')->where('symbol', $this->selectedSymbol)->where('is_active', true)->first();
        if (! $pair) {
            $this->tradeError = true;
            $this->tradeFeedback = 'Selected trading pair is inactive or not found.';
            return;
        }

        $latestCandle = DB::table('market_candles')
            ->where('trading_pair_id', $pair->id)
            ->orderByDesc('open_time')
            ->first();

        if (! $latestCandle) {
            $this->tradeError = true;
            $this->tradeFeedback = "No market price available for {$pair->symbol}.";
            return;
        }

        $entryPrice = (float) $latestCandle->close;
        $slPct = max(0.2, (float) $this->stopLossPct) / 100.0;
        $tpPct = max(0.4, (float) $this->takeProfitPct) / 100.0;
        $stopLossPrice = round($entryPrice * (1.0 - $slPct), 8);
        $takeProfitPrice = round($entryPrice * (1.0 + $tpPct), 8);

        $tradingMode = DB::table('bot_settings')->where('setting_key', 'trading_mode')->value('setting_value') ?? 'paper';
        if ($tradingMode === 'live') {
            $this->tradeError = true;
            $this->tradeFeedback = 'Live trading is locked. Switch to paper or testnet mode.';
            return;
        }

        $snapshot = DB::table('portfolio_snapshots')
            ->where('trading_mode', $tradingMode)
            ->orderByDesc('captured_at')
            ->first();

        $totalEquity = (string) ($snapshot->total_equity_usdt ?? 10000);
        $availableBalance = (string) ($snapshot->available_balance_usdt ?? 10000);

        $openSymbols = DB::table('positions')
            ->join('trading_pairs', 'positions.trading_pair_id', '=', 'trading_pairs.id')
            ->where('positions.trading_mode', $tradingMode)
            ->where('positions.status', 'open')
            ->pluck('trading_pairs.symbol')
            ->all();

        $baseUrl = rtrim((string) config('services.ai_engine.url', 'http://127.0.0.1:8001'), '/');
        $token = (string) config('services.ai_engine.token', '');
        $idempotencyKey = (string) Str::uuid();

        $account = DB::table('exchange_accounts')
            ->where('environment', 'testnet')
            ->where('is_active', true)
            ->orderByDesc('id')
            ->first();

        $cred = $account
            ? DB::table('api_credentials')->where('exchange_account_id', $account->id)->where('is_revoked', false)->first()
            : null;

        if ($tradingMode === 'testnet' && $cred) {
            $response = Http::timeout(20)
                ->withHeaders(['X-Internal-Token' => $token, 'Accept' => 'application/json'])
                ->post("{$baseUrl}/internal/v1/execution/testnet-order", [
                    'idempotency_key' => $idempotencyKey,
                    'symbol' => $pair->symbol,
                    'strategy_code' => $this->strategyCode,
                    'entry_price' => (string) $entryPrice,
                    'stop_loss_price' => (string) $stopLossPrice,
                    'take_profit_price' => (string) $takeProfitPrice,
                    'total_equity_usdt' => $totalEquity,
                    'available_balance_usdt' => $availableBalance,
                    'peak_equity_usdt' => $totalEquity,
                    'open_positions_symbols' => $openSymbols,
                    'emergency_stop_active' => false,
                    'api_key' => $vault->decrypt($cred->encrypted_api_key),
                    'api_secret' => $vault->decrypt($cred->encrypted_api_secret),
                ]);
        } else {
            $response = Http::timeout(10)
                ->withHeaders(['X-Internal-Token' => $token, 'Accept' => 'application/json'])
                ->post("{$baseUrl}/internal/v1/risk/evaluate", [
                    'symbol' => $pair->symbol,
                    'entry_price' => (string) $entryPrice,
                    'stop_loss_price' => (string) $stopLossPrice,
                    'take_profit_price' => (string) $takeProfitPrice,
                    'total_equity_usdt' => $totalEquity,
                    'available_balance_usdt' => $availableBalance,
                    'peak_equity_usdt' => $totalEquity,
                    'open_positions_symbols' => $openSymbols,
                    'emergency_stop_active' => false,
                ]);
        }

        if (! $response->successful()) {
            $this->tradeError = true;
            $this->tradeFeedback = 'AI Engine request failed: HTTP ' . $response->status();
            return;
        }

        $data = $response->json();
        if (! ($data['approved'] ?? false)) {
            $this->tradeError = true;
            $this->tradeFeedback = 'Risk Engine Rejected: ' . ($data['reason'] ?? 'Policy violation');
            return;
        }

        $now = now();
        $strategy = DB::table('strategies')->where('code', $this->strategyCode)->first();
        $filledQty = $data['filled_qty'] ?? $data['position_qty'] ?? '0';
        $fillPrice = $data['avg_fill_price'] ?? (string) $entryPrice;
        $clientOrderId = $data['client_order_id'] ?? $idempotencyKey;
        $exchangeOrderId = $data['exchange_order_id'] ?? ('paper-' . substr($clientOrderId, 0, 12));

        $signalId = DB::table('trading_signals')->insertGetId([
            'idempotency_key' => $idempotencyKey,
            'trading_pair_id' => $pair->id,
            'strategy_id' => $strategy->id ?? 1,
            'trading_mode' => $tradingMode,
            'signal' => 'BUY',
            'market_regime' => 'operator_verified',
            'confidence' => '0.750000',
            'expected_net_return' => (string) $tpPct,
            'estimated_downside_risk' => (string) $slPct,
            'entry_price' => (string) $entryPrice,
            'stop_loss_price' => (string) $stopLossPrice,
            'take_profit_price' => (string) $takeProfitPrice,
            'suggested_position_size' => (string) $filledQty,
            'technical_indicators' => json_encode(['sl_pct' => $this->stopLossPct, 'tp_pct' => $this->takeProfitPct]),
            'explanation' => 'UI operator-initiated risk-approved BUY order.',
            'status' => 'executed',
            'expires_at' => $now->copy()->addMinutes(15),
            'created_at' => $now,
            'updated_at' => $now,
        ]);

        if ($account) {
            DB::table('trade_orders')->insert([
                'client_order_id' => $clientOrderId,
                'exchange_order_id' => $exchangeOrderId,
                'exchange_account_id' => $account->id,
                'trading_pair_id' => $pair->id,
                'trading_signal_id' => $signalId,
                'trading_mode' => $tradingMode,
                'side' => 'BUY',
                'order_type' => 'MARKET',
                'status' => 'filled',
                'requested_qty' => (string) $filledQty,
                'filled_qty' => (string) $filledQty,
                'avg_fill_price' => (string) $fillPrice,
                'submitted_at' => $now,
                'reconciled_at' => $now,
                'created_at' => $now,
                'updated_at' => $now,
            ]);

            DB::table('positions')->insert([
                'exchange_account_id' => $account->id,
                'trading_pair_id' => $pair->id,
                'strategy_id' => $strategy->id ?? 1,
                'trading_mode' => $tradingMode,
                'status' => 'open',
                'quantity' => (string) $filledQty,
                'entry_price' => (string) $fillPrice,
                'current_price' => (string) $fillPrice,
                'stop_loss_price' => (string) $stopLossPrice,
                'take_profit_price' => (string) $takeProfitPrice,
                'opened_at' => $now,
                'created_at' => $now,
                'updated_at' => $now,
            ]);
        }

        $this->tradeError = false;
        $this->tradeFeedback = strtoupper($tradingMode) . " BUY executed for {$pair->symbol}: {$filledQty} @ \${$fillPrice} (Order {$exchangeOrderId}).";
    }

    public function render()
    {
        $pairs = DB::table('trading_pairs')->where('is_active', true)->orderBy('symbol')->get();
        $strategies = DB::table('strategies')->where('is_enabled', true)->orderBy('id')->get();
        $activePair = $pairs->firstWhere('symbol', $this->selectedSymbol) ?? $pairs->first();

        $candles = $activePair
            ? DB::table('market_candles')
                ->where('trading_pair_id', $activePair->id)
                ->where('timeframe', $this->timeframe)
                ->orderByDesc('open_time')
                ->limit(250)
                ->get()
                ->reverse()
                ->values()
            : collect();

        $chartCandles = $candles->map(static fn ($c) => [
            'time' => Carbon::parse($c->open_time, 'UTC')->timestamp,
            'open' => (float) $c->open,
            'high' => (float) $c->high,
            'low' => (float) $c->low,
            'close' => (float) $c->close,
        ])->values()->all();

        $recentSignals = DB::table('trading_signals')
            ->join('trading_pairs', 'trading_signals.trading_pair_id', '=', 'trading_pairs.id')
            ->orderByDesc('trading_signals.created_at')
            ->limit(15)
            ->select('trading_signals.*', 'trading_pairs.symbol')
            ->get();

        $recentOrders = DB::table('trade_orders')
            ->join('trading_pairs', 'trade_orders.trading_pair_id', '=', 'trading_pairs.id')
            ->orderByDesc('trade_orders.created_at')
            ->limit(20)
            ->select('trade_orders.*', 'trading_pairs.symbol')
            ->get();

        $chartMarkers = $activePair
            ? DB::table('trade_orders')
                ->where('trading_pair_id', $activePair->id)
                ->where('status', 'filled')
                ->orderBy('created_at')
                ->limit(50)
                ->get()
                ->map(static fn ($o) => [
                    'time' => Carbon::parse($o->created_at, 'UTC')->timestamp,
                    'position' => $o->side === 'BUY' ? 'belowBar' : 'aboveBar',
                    'color' => $o->side === 'BUY' ? '#10b981' : '#ef4444',
                    'shape' => $o->side === 'BUY' ? 'arrowUp' : 'arrowDown',
                    'text' => $o->side,
                ])
                ->values()
                ->all()
            : [];

        $openPositions = DB::table('positions')
            ->join('trading_pairs', 'positions.trading_pair_id', '=', 'trading_pairs.id')
            ->where('positions.status', 'open')
            ->orderByDesc('positions.opened_at')
            ->select('positions.*', 'trading_pairs.symbol')
            ->get();

        return view('livewire.trading-terminal', [
            'pairs' => $pairs,
            'strategies' => $strategies,
            'activePair' => $activePair,
            'candles' => $candles,
            'chartCandles' => $chartCandles,
            'chartMarkers' => $chartMarkers,
            'recentSignals' => $recentSignals,
            'recentOrders' => $recentOrders,
            'openPositions' => $openPositions,
        ]);
    }
}
