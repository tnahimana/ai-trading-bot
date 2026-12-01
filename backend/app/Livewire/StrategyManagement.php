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

    public function render()
    {
        $strategies = DB::table('strategies')->orderBy('id')->get();
        $pairs = DB::table('trading_pairs')->orderBy('symbol')->get();

        return view('livewire.strategy-management', [
            'strategies' => $strategies,
            'pairs' => $pairs,
        ]);
    }
}
