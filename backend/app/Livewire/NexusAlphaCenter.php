<?php

namespace App\Livewire;

use App\Enums\UserRole;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;
use Livewire\Attributes\Layout;
use Livewire\Attributes\Title;
use Livewire\Component;

#[Layout('components.layouts.app')]
#[Title('NEXUS ALPHA Intelligence Center')]
class NexusAlphaCenter extends Component
{
    public string $statusMessage = '';

    private function authorizeControl(): \App\Models\User
    {
        $user = auth()->user();
        if (! $user || ! $user->hasRole(UserRole::ADMIN, UserRole::TRADER)) {
            abort(403, 'Unauthorized to control NEXUS ALPHA.');
        }
        return $user;
    }

    private function updateSetting(string $key, string $value, string $auditAction): void
    {
        $user = $this->authorizeControl();
        $old = DB::table('bot_settings')->where('setting_key', $key)->value('setting_value');
        $now = now();

        DB::table('bot_settings')->updateOrInsert(
            ['setting_key' => $key],
            ['setting_value' => $value, 'updated_at' => $now]
        );

        DB::table('audit_logs')->insert([
            'user_id' => $user->id,
            'action' => $auditAction,
            'target_type' => 'bot_settings',
            'ip_address' => request()->ip(),
            'old_values' => json_encode([$key => $old]),
            'new_values' => json_encode([$key => $value]),
            'created_at' => $now,
        ]);
    }

    public function setAgentEnabled(string $enabled): void
    {
        $val = $enabled === 'true' ? 'true' : 'false';
        $this->updateSetting('nexus_alpha_enabled', $val, 'nexus_alpha.toggled');
        $this->statusMessage = $val === 'true'
            ? 'NEXUS ALPHA autonomous paper trading enabled.'
            : 'NEXUS ALPHA new trade initiation paused (protective position monitoring remains active).';
    }

    public function setMode(string $mode): void
    {
        $safeMode = in_array($mode, ['paper', 'observation'], true) ? $mode : 'paper';
        $this->updateSetting('nexus_alpha_mode', $safeMode, 'nexus_alpha.mode_changed');
        $this->statusMessage = "NEXUS ALPHA mode set to {$safeMode}.";
    }

    public function setMarketScope(string $scope): void
    {
        $safeScope = in_array($scope, ['multi', 'forex', 'crypto'], true) ? $scope : 'multi';
        $this->updateSetting('nexus_alpha_market_scope', $safeScope, 'nexus_alpha.scope_changed');
        $this->statusMessage = "NEXUS ALPHA market scope set to {$safeScope}.";
    }

    public function triggerEmergencyStop(): void
    {
        $this->updateSetting('nexus_alpha_enabled', 'false', 'nexus_alpha.emergency_stop');
        $this->updateSetting('nexus_alpha_auto_execution', 'false', 'nexus_alpha.emergency_stop_exec');
        $this->statusMessage = 'EMERGENCY STOP activated: NEXUS ALPHA execution halted.';
    }

    public function render()
    {
        $enabled = (DB::table('bot_settings')->where('setting_key', 'nexus_alpha_enabled')->value('setting_value') ?? 'true') === 'true';
        $mode = DB::table('bot_settings')->where('setting_key', 'nexus_alpha_mode')->value('setting_value') ?? 'paper';
        $scope = DB::table('bot_settings')->where('setting_key', 'nexus_alpha_market_scope')->value('setting_value') ?? 'multi';
        $liveLocked = (DB::table('bot_settings')->where('setting_key', 'global_live_trading_enabled')->value('setting_value') ?? 'false') === 'false';

        $health = Schema::hasTable('agent_health')
            ? DB::table('agent_health')->where('agent_code', 'nexus_alpha')->first()
            : null;

        $agents = Schema::hasTable('ai_agents')
            ? DB::table('ai_agents')->orderBy('id')->get()
            : collect();

        $decisions = Schema::hasTable('agent_decisions')
            ? DB::table('agent_decisions')->orderByDesc('decision_timestamp')->limit(15)->get()
            : collect();

        $opportunitiesCount = Schema::hasTable('agent_opportunities')
            ? DB::table('agent_opportunities')->count()
            : 0;
        $rejectedCount = Schema::hasTable('agent_rejected_signals')
            ? DB::table('agent_rejected_signals')->count()
            : 0;
        $costToday = Schema::hasTable('agent_cost_tracking')
            ? (float) (DB::table('agent_cost_tracking')->orderByDesc('usage_date')->value('estimated_cost_usd') ?? 0)
            : 0.0;

        return view('livewire.nexus-alpha-center', [
            'enabled' => $enabled,
            'mode' => $mode,
            'scope' => $scope,
            'liveLocked' => $liveLocked,
            'health' => $health,
            'agents' => $agents,
            'decisions' => $decisions,
            'opportunitiesCount' => $opportunitiesCount,
            'rejectedCount' => $rejectedCount,
            'costToday' => $costToday,
        ]);
    }
}
