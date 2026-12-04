<?php

namespace App\Livewire;

use Illuminate\Support\Facades\DB;
use Livewire\Attributes\Layout;
use Livewire\Attributes\Title;
use Livewire\Component;

#[Layout('components.layouts.app')]
#[Title('AI Intelligence Center')]
class AiIntelligenceCenter extends Component
{
    public function render()
    {
        $tradingMode = DB::table('bot_settings')->where('setting_key', 'trading_mode')->value('setting_value') ?? 'paper';

        $models = DB::table('ai_models')
            ->orderByRaw("CASE status WHEN 'champion' THEN 0 WHEN 'shadow' THEN 1 ELSE 2 END")
            ->orderByDesc('id')
            ->get();

        $trainingRuns = DB::table('model_training_runs')
            ->join('ai_models', 'model_training_runs.ai_model_id', '=', 'ai_models.id')
            ->orderByDesc('model_training_runs.created_at')
            ->limit(10)
            ->select('model_training_runs.*', 'ai_models.name as model_name', 'ai_models.algorithm')
            ->get();

        $regimes = DB::table('trading_pairs')
            ->where('trading_pairs.is_active', true)
            ->leftJoin('market_regimes', function ($join) {
                $join->on('trading_pairs.id', '=', 'market_regimes.trading_pair_id')
                    ->whereRaw('market_regimes.id = (SELECT MAX(mr2.id) FROM market_regimes mr2 WHERE mr2.trading_pair_id = trading_pairs.id)');
            })
            ->orderBy('trading_pairs.symbol')
            ->select(
                'trading_pairs.symbol',
                'market_regimes.regime',
                'market_regimes.confidence',
                'market_regimes.volatility_score',
                'market_regimes.trend_strength',
                'market_regimes.detected_at'
            )
            ->get();

        $explanations = DB::table('trading_signals')
            ->join('trading_pairs', 'trading_signals.trading_pair_id', '=', 'trading_pairs.id')
            ->leftJoin('strategies', 'trading_signals.strategy_id', '=', 'strategies.id')
            ->where('trading_signals.trading_mode', $tradingMode)
            ->orderByDesc('trading_signals.created_at')
            ->limit(10)
            ->select(
                'trading_signals.signal',
                'trading_signals.confidence',
                'trading_signals.expected_net_return',
                'trading_signals.market_regime',
                'trading_signals.status',
                'trading_signals.technical_indicators',
                'trading_signals.explanation',
                'trading_signals.created_at',
                'trading_pairs.symbol',
                'strategies.name as strategy_name'
            )
            ->get();

        // Loss Analysis Center (actual DB records)
        $lossesBySymbol = DB::table('trades')
            ->join('trading_pairs', 'trades.trading_pair_id', '=', 'trading_pairs.id')
            ->where('trades.trading_mode', $tradingMode)
            ->where('trades.net_pnl', '<=', 0)
            ->groupBy('trading_pairs.symbol')
            ->selectRaw('trading_pairs.symbol, COUNT(*) as loss_count, SUM(trades.net_pnl) as total_loss, SUM(trades.total_fees) as total_fees')
            ->orderBy('total_loss')
            ->get();

        $lossesByStrategy = DB::table('trades')
            ->leftJoin('strategies', 'trades.strategy_id', '=', 'strategies.id')
            ->where('trades.trading_mode', $tradingMode)
            ->where('trades.net_pnl', '<=', 0)
            ->groupBy('strategies.name')
            ->selectRaw('COALESCE(strategies.name, "Unknown") as strategy_name, COUNT(*) as loss_count, SUM(trades.net_pnl) as total_loss, SUM(trades.total_fees) as total_fees')
            ->orderBy('total_loss')
            ->get();

        $lossesByReason = DB::table('trades')
            ->where('trading_mode', $tradingMode)
            ->where('net_pnl', '<=', 0)
            ->groupBy('exit_reason')
            ->selectRaw('COALESCE(exit_reason, "unknown") as exit_reason, COUNT(*) as loss_count, SUM(net_pnl) as total_loss')
            ->orderBy('total_loss')
            ->get();

        // Capital Protection Telemetry
        $risk = DB::table('risk_settings')->where('is_active', true)->first();
        $realizedPnl = (float) DB::table('trades')->where('trading_mode', $tradingMode)->sum('net_pnl');
        $dailyPnl = (float) DB::table('trades')->where('trading_mode', $tradingMode)->where('closed_at', '>=', now()->utc()->startOfDay())->sum('net_pnl');
        $weeklyPnl = (float) DB::table('trades')->where('trading_mode', $tradingMode)->where('closed_at', '>=', now()->utc()->subDays(7))->sum('net_pnl');
        $openPositions = DB::table('positions')->where('trading_mode', $tradingMode)->where('status', 'open')->get();
        $allocatedUsdt = 0.0;
        foreach ($openPositions as $op) {
            $allocatedUsdt += (float) $op->quantity * (float) ($op->current_price ?? $op->entry_price);
        }
        $equity = max(1.0, 10000.0 + $realizedPnl);
        $exposurePct = ($allocatedUsdt / $equity) * 100.0;

        return view('livewire.ai-intelligence-center', [
            'tradingMode' => $tradingMode,
            'models' => $models,
            'trainingRuns' => $trainingRuns,
            'regimes' => $regimes,
            'explanations' => $explanations,
            'lossesBySymbol' => $lossesBySymbol,
            'lossesByStrategy' => $lossesByStrategy,
            'lossesByReason' => $lossesByReason,
            'risk' => $risk,
            'dailyPnl' => $dailyPnl,
            'weeklyPnl' => $weeklyPnl,
            'exposurePct' => $exposurePct,
        ]);
    }
}
