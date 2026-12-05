<?php

namespace Tests\Feature;

use App\Enums\UserRole;
use App\Livewire\NexusAlphaCenter;
use App\Models\User;
use Database\Seeders\NexusCoreSeeder;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;
use Livewire\Livewire;
use Tests\TestCase;

class NexusAlphaTest extends TestCase
{
    use RefreshDatabase;

    public function test_all_19_nexus_alpha_tables_and_agents_are_migrated(): void
    {
        $this->seed(NexusCoreSeeder::class);

        $tables = [
            'ai_agents',
            'agent_instances',
            'agent_tasks',
            'agent_health',
            'agent_analysis',
            'agent_market_observations',
            'agent_decisions',
            'agent_decision_evidence',
            'agent_memory',
            'agent_predictions',
            'agent_opportunities',
            'agent_rejected_signals',
            'agent_learning_events',
            'agent_performance',
            'agent_configuration_versions',
            'agent_execution_logs',
            'agent_cost_tracking',
            'strategy_research_runs',
            'shadow_trading_results',
        ];

        foreach ($tables as $table) {
            $this->assertTrue(Schema::hasTable($table), "Missing NEXUS ALPHA table: {$table}");
        }

        $this->assertSame(12, DB::table('ai_agents')->count());
        $this->assertSame('true', DB::table('bot_settings')->where('setting_key', 'nexus_alpha_enabled')->value('setting_value'));
        $this->assertSame('paper', DB::table('bot_settings')->where('setting_key', 'nexus_alpha_mode')->value('setting_value'));
    }

    public function test_nexus_alpha_dashboard_route_and_rbac_controls(): void
    {
        $this->seed(NexusCoreSeeder::class);

        $this->get('/nexus-alpha')->assertRedirect('/login');

        $viewer = User::factory()->create(['role' => UserRole::VIEWER]);
        $this->actingAs($viewer)->get('/nexus-alpha')->assertStatus(200)->assertSee('NEXUS ALPHA Intelligence Center');

        Livewire::test(NexusAlphaCenter::class)
            ->call('setAgentEnabled', 'false')
            ->assertForbidden();

        $trader = User::factory()->create(['role' => UserRole::TRADER]);
        $this->actingAs($trader);

        Livewire::test(NexusAlphaCenter::class)
            ->call('setMode', 'observation')
            ->call('setMarketScope', 'forex')
            ->call('triggerEmergencyStop');

        $this->assertSame('observation', DB::table('bot_settings')->where('setting_key', 'nexus_alpha_mode')->value('setting_value'));
        $this->assertSame('forex', DB::table('bot_settings')->where('setting_key', 'nexus_alpha_market_scope')->value('setting_value'));
        $this->assertSame('false', DB::table('bot_settings')->where('setting_key', 'nexus_alpha_enabled')->value('setting_value'));
        $this->assertDatabaseHas('audit_logs', [
            'user_id' => $trader->id,
            'action' => 'nexus_alpha.emergency_stop',
        ]);
    }
}
