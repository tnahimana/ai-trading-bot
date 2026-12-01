<?php

namespace App\Livewire;

use App\Enums\UserRole;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Http;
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
    public string $initialCapital = '10000';
    public string $slippageBps = '5.0';
    public string $statusMessage = '';

    public function launchBacktest(): void
    {
        $user = auth()->user();
        if (! $user || ! $user->hasRole(UserRole::ADMIN, UserRole::TRADER)) {
            abort(403, 'Unauthorized to launch backtests.');
        }

        $strategy = DB::table('strategies')->where('id', $this->strategyId)->first();
        $pair = DB::table('trading_pairs')->where('id', $this->pairId)->first();
        if (! $strategy || ! $pair) {
            $this->statusMessage = 'Invalid strategy or trading pair.';
            return;
        }

        $candles = DB::table('market_candles')
            ->where('trading_pair_id', $pair->id)
            ->where('timeframe', $this->timeframe)
            ->orderBy('open_time')
            ->get(['open', 'high', 'low', 'close', 'volume'])
            ->map(static fn ($c) => [
                'open' => (float) $c->open,
                'high' => (float) $c->high,
                'low' => (float) $c->low,
                'close' => (float) $c->close,
                'volume' => (float) $c->volume,
            ])
            ->all();

        if (count($candles) < 80) {
            $this->statusMessage = 'Insufficient ingested candles for this pair/timeframe (need at least 80).';
            return;
        }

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
            'start_date' => $now,
            'end_date' => $now,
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

        $this->statusMessage = "Backtest #{$runId} completed ({$pair->symbol} / {$strategy->name}).";
    }

    public function render()
    {
        $strategies = DB::table('strategies')->orderBy('id')->get();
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
