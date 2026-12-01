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
        $models = DB::table('ai_models')->orderBy('status')->get();
        $predictions = DB::table('model_predictions')
            ->join('trading_pairs', 'model_predictions.trading_pair_id', '=', 'trading_pairs.id')
            ->orderByDesc('model_predictions.predicted_at')
            ->limit(15)
            ->select('model_predictions.*', 'trading_pairs.symbol')
            ->get();

        $trainingRuns = DB::table('model_training_runs')
            ->join('ai_models', 'model_training_runs.ai_model_id', '=', 'ai_models.id')
            ->orderByDesc('model_training_runs.created_at')
            ->limit(10)
            ->select('model_training_runs.*', 'ai_models.name as model_name', 'ai_models.algorithm')
            ->get();

        $sentiments = DB::table('sentiment_records')
            ->orderByDesc('published_at')
            ->limit(10)
            ->get();

        $explanations = DB::table('trading_signals')
            ->join('trading_pairs', 'trading_signals.trading_pair_id', '=', 'trading_pairs.id')
            ->orderByDesc('trading_signals.created_at')
            ->limit(8)
            ->select('trading_signals.signal', 'trading_signals.confidence', 'trading_signals.explanation', 'trading_signals.created_at', 'trading_pairs.symbol')
            ->get();

        return view('livewire.ai-intelligence-center', [
            'models' => $models,
            'predictions' => $predictions,
            'trainingRuns' => $trainingRuns,
            'sentiments' => $sentiments,
            'explanations' => $explanations,
        ]);
    }
}
