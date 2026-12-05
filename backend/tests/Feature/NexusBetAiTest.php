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

        // Seed 2 fixtures + predictions and verify Auto-Suggest Combo
        $now = now();
        DB::table('sports_fixtures')->insert([
            ['fixture_uid' => 'fx-c1', 'sport_code' => 'football', 'competition_code' => 'EPL', 'home_team' => 'Arsenal', 'away_team' => 'Chelsea', 'kickoff_utc' => $now->copy()->addHours(2), 'status' => 'scheduled', 'created_at' => $now, 'updated_at' => $now],
            ['fixture_uid' => 'fx-c2', 'sport_code' => 'football', 'competition_code' => 'PD', 'home_team' => 'Barcelona', 'away_team' => 'Sevilla', 'kickoff_utc' => $now->copy()->addHours(4), 'status' => 'scheduled', 'created_at' => $now, 'updated_at' => $now],
        ]);
        DB::table('sports_predictions')->insert([
            ['prediction_uid' => 'p-c1', 'fixture_uid' => 'fx-c1', 'competition_code' => 'EPL', 'market_code' => '1x2', 'predicted_outcome' => 'home', 'model_probability' => 0.58, 'fair_odds' => 1.72, 'quality_score' => 62, 'quality_class' => 'moderate_quality', 'status' => 'active', 'created_at' => $now, 'updated_at' => $now],
            ['prediction_uid' => 'p-c2', 'fixture_uid' => 'fx-c2', 'competition_code' => 'PD', 'market_code' => 'over_2_5', 'predicted_outcome' => 'over_2_5', 'model_probability' => 0.62, 'fair_odds' => 1.61, 'quality_score' => 64, 'quality_class' => 'moderate_quality', 'status' => 'active', 'created_at' => $now, 'updated_at' => $now],
        ]);

        Livewire::test(SportsHub::class)
            ->call('suggestComboPredictions')
            ->assertSet('suggestedCombo.combined_odds', 2.77);

        $component = Livewire::test(SportsHub::class);
        foreach ([
            'overview',
            'predictions',
            'matches',
            'odds',
            'value',
            'accumulator',
            'agents',
            'bankroll',
            'models',
            'providers',
            'settings',
        ] as $tab) {
            $component->call('setTab', $tab)
                ->assertSet('activeTab', $tab)
                ->assertStatus(200);
        }

        $component->call('placeVirtualBet', 'p-c1');

        $this->assertDatabaseHas('sports_virtual_bets', [
            'prediction_uid' => 'p-c1',
            'stake' => 10.00,
        ]);
        $this->assertDatabaseHas('sports_virtual_bankrolls', [
            'current_balance' => 990.00,
        ]);

        $admin = \App\Models\User::factory()->create(['role' => \App\Enums\UserRole::ADMIN]);
        $this->actingAs($admin);

        Livewire::test(SportsHub::class)
            ->call('setChampionModel', 'elo_rating_v1')
            ->assertStatus(200);

        $viewer = \App\Models\User::factory()->create(['role' => \App\Enums\UserRole::VIEWER]);
        $this->actingAs($viewer);

        Livewire::test(SportsHub::class)
            ->call('setChampionModel', 'elo_rating_v1')
            ->assertForbidden();
    }

    public function test_sports_settlement_filters_combo_bet_and_bankroll_controls(): void
    {
        $admin = \App\Models\User::factory()->create(['role' => \App\Enums\UserRole::ADMIN]);
        $this->actingAs($admin);

        $now = now();
        \Illuminate\Support\Facades\DB::table('sports_fixtures')->insert([
            [
                'fixture_uid' => 'fx-settle-1',
                'sport_code' => 'football',
                'competition_code' => 'EPL',
                'home_team' => 'Arsenal',
                'away_team' => 'Chelsea',
                'kickoff_utc' => $now->copy()->subHours(3),
                'status' => 'finished',
                'provider_source' => 'espn',
                'created_at' => $now,
                'updated_at' => $now,
            ],
            [
                'fixture_uid' => 'fx-open-2',
                'sport_code' => 'football',
                'competition_code' => 'UCL',
                'home_team' => 'Real Madrid',
                'away_team' => 'Bayern Munich',
                'kickoff_utc' => $now->copy()->addHours(3),
                'status' => 'scheduled',
                'provider_source' => 'espn',
                'created_at' => $now,
                'updated_at' => $now,
            ],
            [
                'fixture_uid' => 'fx-open-3',
                'sport_code' => 'football',
                'competition_code' => 'LALIGA',
                'home_team' => 'Barcelona',
                'away_team' => 'Atletico Madrid',
                'kickoff_utc' => $now->copy()->addHours(5),
                'status' => 'scheduled',
                'provider_source' => 'espn',
                'created_at' => $now,
                'updated_at' => $now,
            ],
        ]);

        \Illuminate\Support\Facades\DB::table('sports_results')->insert([
            'fixture_uid' => 'fx-settle-1',
            'home_goals' => 2,
            'away_goals' => 1,
            'final_status' => 'finished',
            'settled_at_utc' => $now,
            'created_at' => $now,
            'updated_at' => $now,
        ]);

        \Illuminate\Support\Facades\DB::table('sports_predictions')->insert([
            [
                'prediction_uid' => 'p-settle-1',
                'fixture_uid' => 'fx-settle-1',
                'competition_code' => 'EPL',
                'market_code' => '1x2',
                'predicted_outcome' => 'home',
                'model_probability' => 0.62,
                'fair_odds' => 1.61,
                'bookmaker_odds' => 1.80,
                'expected_value' => 0.116,
                'quality_score' => 75,
                'quality_class' => 'high_confidence',
                'status' => 'active',
                'created_at' => $now,
                'updated_at' => $now,
            ],
            [
                'prediction_uid' => 'p-open-2',
                'fixture_uid' => 'fx-open-2',
                'competition_code' => 'UCL',
                'market_code' => '1x2',
                'predicted_outcome' => 'home',
                'model_probability' => 0.58,
                'fair_odds' => 1.72,
                'bookmaker_odds' => 1.90,
                'expected_value' => 0.102,
                'quality_score' => 70,
                'quality_class' => 'high_confidence',
                'status' => 'active',
                'created_at' => $now,
                'updated_at' => $now,
            ],
            [
                'prediction_uid' => 'p-open-3',
                'fixture_uid' => 'fx-open-3',
                'competition_code' => 'LALIGA',
                'market_code' => '1x2',
                'predicted_outcome' => 'home',
                'model_probability' => 0.60,
                'fair_odds' => 1.67,
                'bookmaker_odds' => 1.85,
                'expected_value' => 0.110,
                'quality_score' => 72,
                'quality_class' => 'high_confidence',
                'status' => 'active',
                'created_at' => $now,
                'updated_at' => $now,
            ],
        ]);

        $hub = Livewire::test(SportsHub::class)
            ->call('placeVirtualBet', 'p-settle-1')
            ->call('settleVirtualBets');

        $this->assertDatabaseHas('sports_prediction_results', [
            'prediction_uid' => 'p-settle-1',
            'settlement_status' => 'won',
        ]);
        $this->assertDatabaseHas('sports_virtual_bets', [
            'prediction_uid' => 'p-settle-1',
            'status' => 'won',
            'net_pnl' => 8.00,
        ]);
        $this->assertDatabaseHas('sports_virtual_bankrolls', [
            'current_balance' => 1008.00,
        ]);

        $hub->set('filterCompetition', 'EPL')
            ->set('searchTeam', 'Arsenal')
            ->assertSee('Arsenal vs Chelsea')
            ->call('resetFilters')
            ->assertSet('filterCompetition', 'all')
            ->assertSet('searchTeam', '');

        $hub->call('suggestComboPredictions')
            ->call('placeSuggestedComboVirtualBet');

        $this->assertDatabaseHas('sports_virtual_bets', [
            'stake' => 10.00,
            'status' => 'pending',
        ]);

        $hub->set('customFixedStake', 25.00)
            ->call('updateFixedStake');

        $this->assertDatabaseHas('sports_virtual_bankrolls', [
            'fixed_stake' => 25.00,
        ]);

        $hub->call('resetVirtualBankroll');
        $this->assertDatabaseHas('sports_virtual_bankrolls', [
            'current_balance' => 1000.00,
            'total_staked' => 0.00,
        ]);
    }
}
