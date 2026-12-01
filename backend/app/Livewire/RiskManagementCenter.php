<?php

namespace App\Livewire;

use App\Enums\UserRole;
use App\Events\RiskAlertTriggered;
use Illuminate\Support\Facades\DB;
use Livewire\Attributes\Layout;
use Livewire\Attributes\Title;
use Livewire\Component;

#[Layout('components.layouts.app')]
#[Title('Risk Management Center')]
class RiskManagementCenter extends Component
{
    public function toggleEmergencyStop(): void
    {
        $user = auth()->user();
        if (! $user || ! $user->hasRole(UserRole::ADMIN, UserRole::TRADER)) {
            abort(403, 'Unauthorized to trigger emergency stop.');
        }

        $risk = DB::table('risk_settings')->where('is_active', true)->first();
        if (! $risk) {
            return;
        }

        $newState = ! (bool) $risk->emergency_stop_active;
        DB::table('risk_settings')->where('id', $risk->id)->update([
            'emergency_stop_active' => $newState,
            'updated_at' => now(),
        ]);

        $tradingMode = DB::table('bot_settings')->where('setting_key', 'trading_mode')->value('setting_value') ?? 'paper';

        DB::table('risk_events')->insert([
            'event_type' => 'emergency_stop',
            'severity' => $newState ? 'critical' : 'info',
            'trading_mode' => $tradingMode,
            'message' => $newState ? 'Emergency stop activated by operator.' : 'Emergency stop cleared by operator.',
            'occurred_at' => now(),
        ]);

        event(new RiskAlertTriggered(
            'emergency_stop',
            $newState ? 'critical' : 'info',
            $newState ? 'Emergency stop activated.' : 'Emergency stop cleared.'
        ));
    }

    public function render()
    {
        $riskSettings = DB::table('risk_settings')->where('is_active', true)->first();
        $riskEvents = DB::table('risk_events')->orderByDesc('occurred_at')->limit(25)->get();

        return view('livewire.risk-management-center', [
            'riskSettings' => $riskSettings,
            'riskEvents' => $riskEvents,
        ]);
    }
}
