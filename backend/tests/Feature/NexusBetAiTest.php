<?php

namespace Tests\Feature;

use App\Enums\UserRole;
use App\Livewire\SportsHub;
use App\Models\User;
use Database\Seeders\NexusCoreSeeder;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;
use Livewire\Livewire;
use Tests\TestCase;

class NexusBetAiTest extends TestCase
{
    use RefreshDatabase;

    public function test_all_32_nexus_bet_ai_tables_and_safe_defaults_exist(): void
    {
        $this->seed(NexusCoreSeeder::class);

        $tables = [
            'sports', 'sports_competitions', 'sports_seasons', 'sports_teams', 'sports_players',
            'sports_fixtures', 'sports_results', 'sports_team_statistics', 'sports_player_statistics',
            'sports_injuries', 'sports_lineups', 'sports_head_to_head', 'sports_data_providers',
            'sports_bookmakers', 'sports_betting_markets', 'sports_odds', 'sports_odds_history',
            'sports_predictions', 'sports_prediction_versions', 'sports_prediction_evidence',
            'sports_prediction_results', 'sports_daily_reports', 'sports_ai_models',
            'sports_model_versions', 'sports_model_metrics', 'sports_backtest_runs',
            'sports_backtest_results', 'sports_virtual_bankrolls', 'sports_virtual_bets',
            'sports_agent_tasks', 'sports_agent_logs', 'sports_api_usage',
        ];

        foreach ($tables as $t) {
            $this->assertTrue(Schema::hasTable($t), "Missing NEXUS BET AI table: {$t}");
        }

        $this->assertSame(7, DB::table('sports')->count());
        $this->assertSame(15, DB::table('sports_competitions')->count());
        $this->assertSame('false', DB::table('bot_settings')->where('setting_key', 'sports_real_money_betting_enabled')->value('setting_value'));
        $this->assertSame('Africa/Kigali', DB::table('bot_settings')->where('setting_key', 'sports_prediction_timezone')->value('setting_value'));
    }

    public function test_sports_hub_and_match_intelligence_routes_and_rbac(): void
    {
        $this->seed(NexusCoreSeeder::class);

        $this->get('/sports')->assertRedirect('/login');
        $this->get('/sports/match')->assertRedirect('/login');

        $viewer = User::factory()->create(['role' => UserRole::VIEWER]);
        $this->actingAs($viewer)->get('/sports')->assertStatus(200)->assertSee('NEXUS BET AI');
        $this->actingAs($viewer)->get('/sports/match')->assertStatus(200)->assertSee('Football Match Intelligence');

        Livewire::test(SportsHub::class)
            ->call('toggleCompetition', 'EPL')
            ->assertForbidden();

        $trader = User::factory()->create(['role' => UserRole::TRADER]);
        $this->actingAs($trader);
        Livewire::test(SportsHub::class)
            ->call('toggleCompetition', 'EPL')
            ->assertSet('statusMessage', 'English Premier League disabled.');

        $this->assertFalse((bool) DB::table('sports_competitions')->where('code', 'EPL')->value('is_enabled'));
        $this->assertDatabaseHas('audit_logs', [
            'user_id' => $trader->id,
            'action' => 'sports_competition.toggled',
        ]);
    }
}
