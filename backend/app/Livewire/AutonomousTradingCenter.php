<?php

namespace App\Livewire;

use App\Enums\UserRole;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;
use Livewire\Attributes\Layout;
use Livewire\Attributes\Title;
use Livewire\Component;

#[Layout('components.layouts.app')]
#[Title('Autonomous Trading Center')]
class AutonomousTradingCenter extends Component
{
    public string $statusMessage = '';

    public function toggleAutoTrading(): void
    {
        $user = auth()->user();
        if (! $user || ! $user->hasRole(UserRole::ADMIN, UserRole::TRADER)) {
            abort(403, 'Unauthorized to control autonomous trading.');
        }

        $current = DB::table('bot_settings')->where('setting_key', 'auto_trading_enabled')->value('setting_value') ?? 'true';
        $next = $current === 'true' ? 'false' : 'true';
        $now = now();

        DB::table('bot_settings')->updateOrInsert(
            ['setting_key' => 'auto_trading_enabled'],
            ['setting_value' => $next, 'updated_at' => $now]
        );

        DB::table('audit_logs')->insert([
            'user_id' => $user->id,
            'action' => 'autonomous_trading.toggled',
            'target_type' => 'bot_settings',
            'ip_address' => request()->ip(),
            'old_values' => json_encode(['auto_trading_enabled' => $current]),
            'new_values' => json_encode(['auto_trading_enabled' => $next]),
            'created_at' => $now,
        ]);

        $this->statusMessage = $next === 'true'
            ? 'Autonomous paper trading enabled.'
            : 'Autonomous paper trading paused (existing positions remain monitored).';
    }

    public function togglePaperCounterTrend(): void
    {
        $user = auth()->user();
        if (! $user || ! $user->hasRole(UserRole::ADMIN, UserRole::TRADER)) {
            abort(403, 'Unauthorized to control counter-trend mode.');
        }

        $current = DB::table('bot_settings')->where('setting_key', 'paper_counter_trend_enabled')->value('setting_value') ?? 'true';
        $next = $current === 'true' ? 'false' : 'true';
        $now = now();

        DB::table('bot_settings')->updateOrInsert(
            ['setting_key' => 'paper_counter_trend_enabled'],
            ['setting_value' => $next, 'updated_at' => $now]
        );

        DB::table('audit_logs')->insert([
            'user_id' => $user->id,
            'action' => 'paper_counter_trend.toggled',
            'target_type' => 'bot_settings',
            'ip_address' => request()->ip(),
            'old_values' => json_encode(['paper_counter_trend_enabled' => $current]),
            'new_values' => json_encode(['paper_counter_trend_enabled' => $next]),
            'created_at' => $now,
        ]);

        $this->statusMessage = $next === 'true'
            ? 'Paper counter-trend mode enabled (50% size when 1d < EMA50 and 4h is neutral/bullish).'
            : 'Paper counter-trend mode disabled (strict 1d EMA50 macro filter enforced).';
    }

    public function render()
    {
        $tradingMode = DB::table('bot_settings')->where('setting_key', 'trading_mode')->value('setting_value') ?? 'paper';
        $autoEnabled = (DB::table('bot_settings')->where('setting_key', 'auto_trading_enabled')->value('setting_value') ?? 'true') === 'true';
        $paperCounterTrendEnabled = (DB::table('bot_settings')->where('setting_key', 'paper_counter_trend_enabled')->value('setting_value') ?? 'true') === 'true';
        $monitoredPairs = DB::table('trading_pairs')->where('is_active', true)->count();
        $risk = DB::table('risk_settings')->where('is_active', true)->first();

        $latestScan = Schema::hasTable('autonomous_scan_runs')
            ? DB::table('autonomous_scan_runs')->orderByDesc('id')->first()
            : null;

        $opportunities = Schema::hasTable('signal_rejections')
            ? DB::table('signal_rejections')->orderByDesc('id')->limit(25)->get()
            : collect();

        $timeline = DB::table('trading_signals')
            ->join('trading_pairs', 'trading_signals.trading_pair_id', '=', 'trading_pairs.id')
            ->leftJoin('strategies', 'trading_signals.strategy_id', '=', 'strategies.id')
            ->where('trading_signals.trading_mode', $tradingMode)
            ->orderByDesc('trading_signals.created_at')
            ->limit(15)
            ->select('trading_signals.*', 'trading_pairs.symbol', 'strategies.name as strategy_name')
            ->get();

        $realizedPnl = (float) DB::table('trades')->where('trading_mode', $tradingMode)->sum('net_pnl');
        $openPositions = DB::table('positions')->where('trading_mode', $tradingMode)->where('status', 'open')->get();
        $allocatedUsdt = 0.0;
        $unrealizedPnl = 0.0;
        foreach ($openPositions as $pos) {
            $px = (float) ($pos->current_price ?? $pos->entry_price);
            $allocatedUsdt += (float) $pos->quantity * $px;
            $unrealizedPnl += (float) ($pos->unrealized_pnl ?? 0);
        }
        $equity = max(1.0, 10000.0 + $realizedPnl + $unrealizedPnl);
        $availableCapital = max(0.0, $equity - $allocatedUsdt);
        $exposurePct = ($allocatedUsdt / $equity) * 100.0;

        return view('livewire.autonomous-trading-center', [
            'tradingMode' => $tradingMode,
            'autoEnabled' => $autoEnabled,
            'paperCounterTrendEnabled' => $paperCounterTrendEnabled,
            'monitoredPairs' => $monitoredPairs,
            'risk' => $risk,
            'latestScan' => $latestScan,
            'opportunities' => $opportunities,
            'timeline' => $timeline,
            'availableCapital' => $availableCapital,
            'exposurePct' => $exposurePct,
        ]);
    }
}
