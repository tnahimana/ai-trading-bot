<?php

namespace App\Livewire;

use App\Enums\UserRole;
use App\Services\PositionTerminationService;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;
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

        $openPositions = DB::table('positions')
            ->join('trading_pairs', 'positions.trading_pair_id', '=', 'trading_pairs.id')
            ->where('positions.trading_mode', $tradingMode)
            ->where('positions.status', 'open')
            ->orderByDesc('positions.opened_at')
            ->select('positions.*', 'trading_pairs.symbol')
            ->get();

        $realizedPnl = (float) DB::table('trades')->where('trading_mode', $tradingMode)->sum('net_pnl');
        $totalFees = (float) DB::table('trades')->where('trading_mode', $tradingMode)->sum('total_fees');

        $allocatedUsdt = 0.0;
        $unrealizedPnl = 0.0;
        foreach ($openPositions as $pos) {
            $px = (float) ($pos->current_price ?? $pos->entry_price);
            $allocatedUsdt += (float) $pos->quantity * $px;
            $unrealizedPnl += (float) ($pos->unrealized_pnl ?? 0);
        }

        $totalEquity = 10000.0 + $realizedPnl + $unrealizedPnl;
        $availableBalance = max(0.0, $totalEquity - $allocatedUsdt);
        $peakSnap = (float) (DB::table('portfolio_snapshots')->where('trading_mode', $tradingMode)->max('total_equity_usdt') ?? 10000.0);
        $peakEquity = max(10000.0, $peakSnap, $totalEquity);
        $drawdownPct = $peakEquity > 0 && $totalEquity < $peakEquity
            ? (($peakEquity - $totalEquity) / $peakEquity) * 100.0
            : 0.0;

        $latestRegime = DB::table('market_regimes')
            ->join('trading_pairs', 'market_regimes.trading_pair_id', '=', 'trading_pairs.id')
            ->orderByDesc('market_regimes.id')
            ->select('market_regimes.*', 'trading_pairs.symbol')
            ->first();

        $championModel = DB::table('ai_models')
            ->where('status', 'champion')
            ->first();

        $recentTrades = DB::table('trades')
            ->join('trading_pairs', 'trades.trading_pair_id', '=', 'trading_pairs.id')
            ->leftJoin('strategies', 'trades.strategy_id', '=', 'strategies.id')
            ->where('trades.trading_mode', $tradingMode)
            ->orderByDesc('trades.closed_at')
            ->limit(10)
            ->select('trades.*', 'trading_pairs.symbol', 'strategies.name as strategy_name')
            ->get();

        $riskSettings = DB::table('risk_settings')->where('is_active', true)->first();

        $forexAccount = Schema::hasTable('paper_trading_accounts')
            ? DB::table('paper_trading_accounts')->where('market_code', 'forex')->first()
            : null;
        $forexInstruments = Schema::hasTable('trading_instruments')
            ? DB::table('trading_instruments')->where('market_code', 'forex')->where('is_active', true)->orderBy('symbol')->limit(5)->get()
            : collect();
        $forexEnabled = (DB::table('bot_settings')->where('setting_key', 'forex_trading_enabled')->value('setting_value') ?? 'true') === 'true';

        return view('livewire.overview', [
            'tradingMode' => $tradingMode,
            'totalEquity' => $totalEquity,
            'availableBalance' => $availableBalance,
            'realizedPnl' => $realizedPnl,
            'unrealizedPnl' => $unrealizedPnl,
            'drawdownPct' => $drawdownPct,
            'maxDrawdownLimit' => (float) ($riskSettings->max_portfolio_drawdown_pct ?? 10.0),
            'openPositions' => $openPositions,
            'recentTrades' => $recentTrades,
            'totalFees' => $totalFees,
            'latestRegime' => $latestRegime,
            'championModel' => $championModel,
            'emergencyStop' => (bool) ($riskSettings->emergency_stop_active ?? false),
            'forexAccount' => $forexAccount,
            'forexInstruments' => $forexInstruments,
            'forexEnabled' => $forexEnabled,
        ]);
    }
}
