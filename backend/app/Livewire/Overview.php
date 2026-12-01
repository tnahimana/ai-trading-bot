<?php

namespace App\Livewire;

use App\Enums\UserRole;
use App\Services\PositionTerminationService;
use Illuminate\Support\Facades\DB;
use Livewire\Attributes\Layout;
use Livewire\Attributes\Title;
use Livewire\Component;

#[Layout('components.layouts.app')]
#[Title('Overview')]
class Overview extends Component
{
    public string $actionMessage = '';
    public bool $actionError = false;

    public function terminatePosition(int $positionId, PositionTerminationService $terminator): void
    {
        $user = auth()->user();
        if (! $user || ! $user->hasRole(UserRole::ADMIN, UserRole::TRADER)) {
            abort(403, 'Unauthorized to terminate trades.');
        }

        $res = $terminator->terminate($positionId, $user);
        $this->actionError = ! $res['ok'];
        $this->actionMessage = $res['message'];
    }
    public function render()
    {
        $tradingMode = DB::table('bot_settings')->where('setting_key', 'trading_mode')->value('setting_value') ?? 'paper';
        $latestSnapshot = DB::table('portfolio_snapshots')
            ->where('trading_mode', $tradingMode)
            ->orderByDesc('captured_at')
            ->first();

        $openPositions = DB::table('positions')
            ->join('trading_pairs', 'positions.trading_pair_id', '=', 'trading_pairs.id')
            ->where('positions.trading_mode', $tradingMode)
            ->where('positions.status', 'open')
            ->select('positions.*', 'trading_pairs.symbol')
            ->get();

        $totalFees = DB::table('trades')
            ->where('trading_mode', $tradingMode)
            ->sum('total_fees');

        $latestRegime = DB::table('market_regimes')
            ->orderByDesc('detected_at')
            ->first();

        $championModel = DB::table('ai_models')
            ->where('status', 'champion')
            ->first();

        $riskSettings = DB::table('risk_settings')->where('is_active', true)->first();

        return view('livewire.overview', [
            'tradingMode' => $tradingMode,
            'latestSnapshot' => $latestSnapshot,
            'openPositions' => $openPositions,
            'totalFees' => $totalFees,
            'latestRegime' => $latestRegime,
            'championModel' => $championModel,
            'emergencyStop' => (bool) ($riskSettings->emergency_stop_active ?? false),
        ]);
    }
}
