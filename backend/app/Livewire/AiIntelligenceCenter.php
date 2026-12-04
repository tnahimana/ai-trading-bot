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
            ->where('trading_signals.trading_mode', $tradingMode)
            ->orderByDesc('trading_signals.created_at')
            ->limit(8)
            ->select('trading_signals.signal', 'trading_signals.confidence', 'trading_signals.explanation', 'trading_signals.created_at', 'trading_pairs.symbol')
            ->get();

        return view('livewire.ai-intelligence-center', [
            'models' => $models,
            'trainingRuns' => $trainingRuns,
            'regimes' => $regimes,
            'explanations' => $explanations,
        ]);
    }
}
