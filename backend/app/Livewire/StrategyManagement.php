<?php

namespace App\Livewire;

use App\Enums\UserRole;
use Illuminate\Support\Facades\DB;
use Livewire\Attributes\Layout;
use Livewire\Attributes\Title;
use Livewire\Component;

#[Layout('components.layouts.app')]
#[Title('Strategy Management')]
class StrategyManagement extends Component
{
    public function toggleStrategy(int $strategyId): void
    {
        $user = auth()->user();
        if (! $user || ! $user->hasRole(UserRole::ADMIN, UserRole::TRADER)) {
            abort(403, 'Unauthorized to modify strategies.');
        }

        $strategy = DB::table('strategies')->where('id', $strategyId)->first();
        if (! $strategy) {
            return;
        }

        $newState = ! (bool) $strategy->is_enabled;
        DB::table('strategies')->where('id', $strategyId)->update([
            'is_enabled' => $newState,
            'updated_at' => now(),
        ]);

        DB::table('audit_logs')->insert([
            'user_id' => $user->id,
            'action' => 'strategy.toggled',
            'target_type' => 'strategies',
            'target_id' => $strategyId,
            'ip_address' => request()->ip(),
            'old_values' => json_encode(['is_enabled' => (bool) $strategy->is_enabled]),
            'new_values' => json_encode(['is_enabled' => $newState]),
            'created_at' => now(),
        ]);
    }

    public function togglePair(int $pairId): void
    {
        $user = auth()->user();
        if (! $user || ! $user->hasRole(UserRole::ADMIN, UserRole::TRADER)) {
            abort(403, 'Unauthorized to modify trading pairs.');
        }

        $pair = DB::table('trading_pairs')->where('id', $pairId)->first();
        if (! $pair) {
            return;
        }

        $newState = ! (bool) $pair->is_active;
        DB::table('trading_pairs')->where('id', $pairId)->update([
            'is_active' => $newState,
            'updated_at' => now(),
        ]);

        DB::table('audit_logs')->insert([
            'user_id' => $user->id,
            'action' => 'pair.toggled',
            'target_type' => 'trading_pairs',
            'target_id' => $pairId,
            'ip_address' => request()->ip(),
            'old_values' => json_encode(['is_active' => (bool) $pair->is_active]),
            'new_values' => json_encode(['is_active' => $newState]),
            'created_at' => now(),
        ]);
    }

    public function render()
    {
        $mode = DB::table('bot_settings')->where('setting_key', 'trading_mode')->value('setting_value') ?? 'paper';
        $strategies = DB::table('strategies')->orderBy('id')->get();
        $pairs = DB::table('trading_pairs')->orderBy('symbol')->get();

        $strategyStats = DB::table('trades')
            ->where('trading_mode', $mode)
            ->selectRaw('strategy_id, COUNT(*) as total_trades, SUM(CASE WHEN net_pnl > 0 THEN 1 ELSE 0 END) as wins, COALESCE(SUM(net_pnl), 0) as net_pnl')
            ->groupBy('strategy_id')
            ->get()
            ->keyBy('strategy_id');

        return view('livewire.strategy-management', [
            'strategies' => $strategies,
            'pairs' => $pairs,
            'strategyStats' => $strategyStats,
        ]);
    }
}
