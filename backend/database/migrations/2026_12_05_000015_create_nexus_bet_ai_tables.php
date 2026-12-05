<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        if (! Schema::hasTable('sports')) {
            Schema::create('sports', function (Blueprint $table) {
                $table->id();
                $table->string('code', 32)->unique();
                $table->string('name', 80);
                $table->boolean('is_enabled')->default(false);
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_competitions')) {
            Schema::create('sports_competitions', function (Blueprint $table) {
                $table->id();
                $table->string('sport_code', 32)->index();
                $table->string('code', 32)->unique();
                $table->string('name', 120);
                $table->string('country', 80)->default('International');
                $table->unsignedTinyInteger('tier')->default(1);
                $table->boolean('is_enabled')->default(true);
                $table->boolean('has_reliable_data')->default(true);
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_seasons')) {
            Schema::create('sports_seasons', function (Blueprint $table) {
                $table->id();
                $table->string('competition_code', 32)->index();
                $table->string('season_label', 24);
                $table->date('start_date')->nullable();
                $table->date('end_date')->nullable();
                $table->boolean('is_current')->default(true);
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_teams')) {
            Schema::create('sports_teams', function (Blueprint $table) {
                $table->id();
                $table->string('team_uid', 64)->unique();
                $table->string('sport_code', 32)->default('football');
                $table->string('name', 120);
                $table->string('country', 80)->nullable();
                $table->decimal('elo_rating', 8, 2)->default(1500.00);
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_players')) {
            Schema::create('sports_players', function (Blueprint $table) {
                $table->id();
                $table->string('player_uid', 64)->unique();
                $table->string('team_uid', 64)->index();
                $table->string('name', 120);
                $table->string('position', 32)->nullable();
                $table->boolean('is_key_player')->default(false);
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_fixtures')) {
            Schema::create('sports_fixtures', function (Blueprint $table) {
                $table->id();
                $table->string('fixture_uid', 80)->unique();
                $table->string('sport_code', 32)->default('football');
                $table->string('competition_code', 32)->index();
                $table->string('home_team', 120);
                $table->string('away_team', 120);
                $table->timestamp('kickoff_utc')->index();
                $table->string('status', 24)->default('scheduled')->index(); // scheduled|live|finished|postponed|void
                $table->string('provider_source', 48)->nullable();
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_results')) {
            Schema::create('sports_results', function (Blueprint $table) {
                $table->id();
                $table->string('fixture_uid', 80)->unique();
                $table->unsignedTinyInteger('home_goals')->nullable();
                $table->unsignedTinyInteger('away_goals')->nullable();
                $table->unsignedTinyInteger('ht_home_goals')->nullable();
                $table->unsignedTinyInteger('ht_away_goals')->nullable();
                $table->string('final_status', 24)->default('finished');
                $table->timestamp('settled_at_utc')->nullable();
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_team_statistics')) {
            Schema::create('sports_team_statistics', function (Blueprint $table) {
                $table->id();
                $table->string('team_uid', 64)->index();
                $table->string('competition_code', 32)->index();
                $table->decimal('xg_for_avg', 6, 3)->default(1.300);
                $table->decimal('xg_against_avg', 6, 3)->default(1.300);
                $table->unsignedInteger('matches_played')->default(0);
                $table->timestamp('captured_utc')->nullable();
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_player_statistics')) {
            Schema::create('sports_player_statistics', function (Blueprint $table) {
                $table->id();
                $table->string('player_uid', 64)->index();
                $table->unsignedInteger('appearances')->default(0);
                $table->unsignedInteger('goals')->default(0);
                $table->unsignedInteger('assists')->default(0);
                $table->decimal('xg', 6, 2)->default(0);
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_injuries')) {
            Schema::create('sports_injuries', function (Blueprint $table) {
                $table->id();
                $table->string('fixture_uid', 80)->index();
                $table->string('team_name', 120);
                $table->string('player_name', 120);
                $table->string('reason', 120);
                $table->string('severity', 24)->default('doubtful');
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_lineups')) {
            Schema::create('sports_lineups', function (Blueprint $table) {
                $table->id();
                $table->string('fixture_uid', 80)->index();
                $table->string('team_name', 120);
                $table->boolean('is_confirmed')->default(false);
                $table->json('starting_xi')->nullable();
                $table->timestamp('announced_utc')->nullable();
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_head_to_head')) {
            Schema::create('sports_head_to_head', function (Blueprint $table) {
                $table->id();
                $table->string('team_a', 120)->index();
                $table->string('team_b', 120)->index();
                $table->unsignedInteger('team_a_wins')->default(0);
                $table->unsignedInteger('draws')->default(0);
                $table->unsignedInteger('team_b_wins')->default(0);
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_data_providers')) {
            Schema::create('sports_data_providers', function (Blueprint $table) {
                $table->id();
                $table->string('code', 48)->unique();
                $table->string('name', 120);
                $table->string('tier', 32)->default('free');
                $table->unsignedInteger('rate_limit_per_min')->default(10);
                $table->boolean('is_enabled')->default(true);
                $table->string('status', 24)->default('standby');
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_bookmakers')) {
            Schema::create('sports_bookmakers', function (Blueprint $table) {
                $table->id();
                $table->string('code', 48)->unique();
                $table->string('name', 120);
                $table->boolean('is_active')->default(true);
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_betting_markets')) {
            Schema::create('sports_betting_markets', function (Blueprint $table) {
                $table->id();
                $table->string('code', 48)->unique();
                $table->string('name', 120);
                $table->boolean('is_enabled')->default(true);
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_odds')) {
            Schema::create('sports_odds', function (Blueprint $table) {
                $table->id();
                $table->string('fixture_uid', 80)->index();
                $table->string('bookmaker_code', 48);
                $table->string('market_code', 48);
                $table->string('outcome', 48);
                $table->decimal('decimal_odds', 8, 4);
                $table->decimal('implied_probability', 8, 6);
                $table->timestamp('captured_utc')->index();
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_odds_history')) {
            Schema::create('sports_odds_history', function (Blueprint $table) {
                $table->id();
                $table->string('fixture_uid', 80)->index();
                $table->string('bookmaker_code', 48);
                $table->string('market_code', 48);
                $table->string('outcome', 48);
                $table->decimal('decimal_odds', 8, 4);
                $table->timestamp('captured_utc')->index();
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_predictions')) {
            Schema::create('sports_predictions', function (Blueprint $table) {
                $table->id();
                $table->string('prediction_uid', 64)->unique();
                $table->string('fixture_uid', 80)->index();
                $table->string('competition_code', 32)->index();
                $table->string('market_code', 48);
                $table->string('predicted_outcome', 48);
                $table->decimal('model_probability', 8, 6);
                $table->decimal('fair_odds', 8, 4);
                $table->decimal('bookmaker_odds', 8, 4)->nullable();
                $table->decimal('expected_value', 8, 4)->default(0);
                $table->decimal('quality_score', 6, 2)->default(0);
                $table->string('quality_class', 48)->default('insufficient_data');
                $table->unsignedInteger('version')->default(1);
                $table->string('status', 24)->default('active'); // active|expired|settled|void
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_prediction_versions')) {
            Schema::create('sports_prediction_versions', function (Blueprint $table) {
                $table->id();
                $table->string('prediction_uid', 64)->index();
                $table->unsignedInteger('version');
                $table->decimal('model_probability', 8, 6);
                $table->decimal('quality_score', 6, 2);
                $table->string('change_reason', 200);
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_prediction_evidence')) {
            Schema::create('sports_prediction_evidence', function (Blueprint $table) {
                $table->id();
                $table->string('prediction_uid', 64)->index();
                $table->string('evidence_type', 24); // supporting | risk
                $table->text('statement');
                $table->string('source', 64)->default('statistical_engine');
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_prediction_results')) {
            Schema::create('sports_prediction_results', function (Blueprint $table) {
                $table->id();
                $table->string('prediction_uid', 64)->unique();
                $table->string('settlement_status', 24); // won|lost|void
                $table->decimal('brier_score', 8, 6)->nullable();
                $table->decimal('simulated_net_pnl', 12, 2)->default(0);
                $table->timestamp('settled_at_utc')->nullable();
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_daily_reports')) {
            Schema::create('sports_daily_reports', function (Blueprint $table) {
                $table->id();
                $table->date('report_date_kigali')->unique();
                $table->unsignedInteger('analyzed_matches')->default(0);
                $table->unsignedInteger('qualifying_count')->default(0);
                $table->unsignedInteger('value_count')->default(0);
                $table->text('summary');
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_ai_models')) {
            Schema::create('sports_ai_models', function (Blueprint $table) {
                $table->id();
                $table->string('code', 48)->unique();
                $table->string('name', 120);
                $table->string('sport_code', 32)->default('football');
                $table->string('status', 24)->default('champion'); // champion|challenger|archived
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_model_versions')) {
            Schema::create('sports_model_versions', function (Blueprint $table) {
                $table->id();
                $table->string('model_code', 48)->index();
                $table->string('version_tag', 48);
                $table->boolean('is_approved')->default(false);
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_model_metrics')) {
            Schema::create('sports_model_metrics', function (Blueprint $table) {
                $table->id();
                $table->string('model_code', 48)->index();
                $table->decimal('brier_score', 8, 5)->default(0);
                $table->decimal('log_loss', 8, 5)->default(0);
                $table->decimal('accuracy_pct', 6, 2)->default(0);
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_backtest_runs')) {
            Schema::create('sports_backtest_runs', function (Blueprint $table) {
                $table->id();
                $table->string('run_uid', 64)->unique();
                $table->string('model_code', 48);
                $table->string('competition_code', 32);
                $table->unsignedInteger('total_bets')->default(0);
                $table->decimal('roi_pct', 8, 2)->default(0);
                $table->decimal('brier_score', 8, 5)->default(0);
                $table->decimal('max_drawdown_pct', 6, 2)->default(0);
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_backtest_results')) {
            Schema::create('sports_backtest_results', function (Blueprint $table) {
                $table->id();
                $table->string('run_uid', 64)->index();
                $table->string('fixture_uid', 80);
                $table->decimal('predicted_prob', 8, 6);
                $table->decimal('decimal_odds', 8, 4);
                $table->decimal('net_pnl', 12, 2);
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_virtual_bankrolls')) {
            Schema::create('sports_virtual_bankrolls', function (Blueprint $table) {
                $table->id();
                $table->string('name', 80)->unique();
                $table->decimal('initial_balance', 14, 2)->default(1000.00);
                $table->decimal('current_balance', 14, 2)->default(1000.00);
                $table->decimal('fixed_stake', 10, 2)->default(10.00);
                $table->decimal('total_staked', 14, 2)->default(0);
                $table->decimal('total_returns', 14, 2)->default(0);
                $table->decimal('max_drawdown_pct', 6, 2)->default(0);
                $table->unsignedInteger('consecutive_losses')->default(0);
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_virtual_bets')) {
            Schema::create('sports_virtual_bets', function (Blueprint $table) {
                $table->id();
                $table->unsignedBigInteger('bankroll_id')->index();
                $table->string('prediction_uid', 64)->index();
                $table->decimal('stake', 10, 2);
                $table->decimal('decimal_odds', 8, 4);
                $table->string('status', 24)->default('pending'); // pending|won|lost|void
                $table->decimal('net_pnl', 12, 2)->default(0);
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_agent_tasks')) {
            Schema::create('sports_agent_tasks', function (Blueprint $table) {
                $table->id();
                $table->string('task_name', 80);
                $table->string('schedule_kigali', 32);
                $table->string('status', 24)->default('idle');
                $table->timestamp('last_run_utc')->nullable();
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_agent_logs')) {
            Schema::create('sports_agent_logs', function (Blueprint $table) {
                $table->id();
                $table->string('agent_name', 64)->index();
                $table->string('status', 24);
                $table->text('message');
                $table->timestamp('logged_at')->index();
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('sports_api_usage')) {
            Schema::create('sports_api_usage', function (Blueprint $table) {
                $table->id();
                $table->string('provider_code', 48)->index();
                $table->date('usage_date')->index();
                $table->unsignedInteger('requests_count')->default(0);
                $table->decimal('estimated_cost_usd', 10, 4)->default(0);
                $table->timestamps();
            });
        }

        $now = now();

        DB::table('sports')->insertOrIgnore([
            ['code' => 'football', 'name' => 'Football (Soccer)', 'is_enabled' => true, 'created_at' => $now, 'updated_at' => $now],
            ['code' => 'basketball', 'name' => 'Basketball', 'is_enabled' => false, 'created_at' => $now, 'updated_at' => $now],
            ['code' => 'tennis', 'name' => 'Tennis', 'is_enabled' => false, 'created_at' => $now, 'updated_at' => $now],
            ['code' => 'baseball', 'name' => 'Baseball', 'is_enabled' => false, 'created_at' => $now, 'updated_at' => $now],
            ['code' => 'american_football', 'name' => 'American Football', 'is_enabled' => false, 'created_at' => $now, 'updated_at' => $now],
            ['code' => 'cricket', 'name' => 'Cricket', 'is_enabled' => false, 'created_at' => $now, 'updated_at' => $now],
            ['code' => 'ice_hockey', 'name' => 'Ice Hockey', 'is_enabled' => false, 'created_at' => $now, 'updated_at' => $now],
        ]);

        $competitions = [
            ['EPL', 'English Premier League', 'England'],
            ['UCL', 'UEFA Champions League', 'Europe'],
            ['UEL', 'UEFA Europa League', 'Europe'],
            ['PD', 'Spanish La Liga', 'Spain'],
            ['BL1', 'German Bundesliga', 'Germany'],
            ['SA', 'Italian Serie A', 'Italy'],
            ['FL1', 'French Ligue 1', 'France'],
            ['PPL', 'Portuguese Primeira Liga', 'Portugal'],
            ['DED', 'Dutch Eredivisie', 'Netherlands'],
            ['BPL', 'Belgian Pro League', 'Belgium'],
            ['ELC', 'English Championship', 'England'],
            ['WC', 'FIFA World Cup', 'International'],
            ['AFCON', 'Africa Cup of Nations', 'Africa'],
            ['CAFCL', 'CAF Champions League', 'Africa'],
            ['RPL', 'Rwanda Premier League', 'Rwanda'],
        ];
        DB::table('sports_competitions')->insertOrIgnore(array_map(fn ($c) => [
            'sport_code' => 'football',
            'code' => $c[0],
            'name' => $c[1],
            'country' => $c[2],
            'tier' => 1,
            'is_enabled' => true,
            'has_reliable_data' => true,
            'created_at' => $now,
            'updated_at' => $now,
        ], $competitions));

        DB::table('sports_data_providers')->insertOrIgnore([
            ['code' => 'football_data_org', 'name' => 'football-data.org v4', 'tier' => 'free', 'rate_limit_per_min' => 10, 'is_enabled' => true, 'status' => 'awaiting_key', 'created_at' => $now, 'updated_at' => $now],
            ['code' => 'api_football', 'name' => 'API-Football v3', 'tier' => 'free', 'rate_limit_per_min' => 10, 'is_enabled' => true, 'status' => 'awaiting_key', 'created_at' => $now, 'updated_at' => $now],
            ['code' => 'the_odds_api', 'name' => 'The Odds API v4', 'tier' => 'free', 'rate_limit_per_min' => 10, 'is_enabled' => true, 'status' => 'awaiting_key', 'created_at' => $now, 'updated_at' => $now],
            ['code' => 'statsbomb_open', 'name' => 'StatsBomb Open Data', 'tier' => 'open', 'rate_limit_per_min' => 60, 'is_enabled' => true, 'status' => 'ready', 'created_at' => $now, 'updated_at' => $now],
        ]);

        DB::table('sports_betting_markets')->insertOrIgnore([
            ['code' => '1x2', 'name' => 'Match Winner (1X2)', 'is_enabled' => true, 'created_at' => $now, 'updated_at' => $now],
            ['code' => 'double_chance', 'name' => 'Double Chance', 'is_enabled' => true, 'created_at' => $now, 'updated_at' => $now],
            ['code' => 'draw_no_bet', 'name' => 'Draw No Bet', 'is_enabled' => true, 'created_at' => $now, 'updated_at' => $now],
            ['code' => 'over_2_5', 'name' => 'Over / Under 2.5 Goals', 'is_enabled' => true, 'created_at' => $now, 'updated_at' => $now],
            ['code' => 'btts', 'name' => 'Both Teams To Score', 'is_enabled' => true, 'created_at' => $now, 'updated_at' => $now],
            ['code' => 'correct_score', 'name' => 'Correct Score Distribution', 'is_enabled' => true, 'created_at' => $now, 'updated_at' => $now],
            ['code' => 'asian_handicap', 'name' => 'Asian Handicap', 'is_enabled' => true, 'created_at' => $now, 'updated_at' => $now],
        ]);

        DB::table('sports_ai_models')->insertOrIgnore([
            ['code' => 'dixon_coles_v1', 'name' => 'Dixon-Coles Low-Score Poisson', 'sport_code' => 'football', 'status' => 'champion', 'created_at' => $now, 'updated_at' => $now],
            ['code' => 'poisson_baseline', 'name' => 'Poisson Goal Distribution', 'sport_code' => 'football', 'status' => 'challenger', 'created_at' => $now, 'updated_at' => $now],
            ['code' => 'elo_rating_v1', 'name' => 'Dynamic Football Elo', 'sport_code' => 'football', 'status' => 'challenger', 'created_at' => $now, 'updated_at' => $now],
            ['code' => 'calibrated_gbdt_v1', 'name' => 'Calibrated HistGradientBoosting', 'sport_code' => 'football', 'status' => 'challenger', 'created_at' => $now, 'updated_at' => $now],
        ]);

        DB::table('sports_virtual_bankrolls')->insertOrIgnore([
            'name' => 'Default Virtual Bankroll',
            'initial_balance' => 1000.00,
            'current_balance' => 1000.00,
            'fixed_stake' => 10.00,
            'total_staked' => 0.00,
            'total_returns' => 0.00,
            'max_drawdown_pct' => 0.00,
            'consecutive_losses' => 0,
            'created_at' => $now,
            'updated_at' => $now,
        ]);

        if (Schema::hasTable('bot_settings')) {
            DB::table('bot_settings')->insertOrIgnore([
                ['setting_key' => 'nexus_bet_ai_enabled', 'setting_value' => 'true', 'description' => 'Enable NEXUS BET AI module', 'is_sensitive' => false, 'created_at' => $now, 'updated_at' => $now],
                ['setting_key' => 'sports_prediction_enabled', 'setting_value' => 'true', 'description' => 'Enable sports prediction engine', 'is_sensitive' => false, 'created_at' => $now, 'updated_at' => $now],
                ['setting_key' => 'sports_football_enabled', 'setting_value' => 'true', 'description' => 'Enable football predictions', 'is_sensitive' => false, 'created_at' => $now, 'updated_at' => $now],
                ['setting_key' => 'sports_prediction_timezone', 'setting_value' => 'Africa/Kigali', 'description' => 'User-facing daily report timezone', 'is_sensitive' => false, 'created_at' => $now, 'updated_at' => $now],
                ['setting_key' => 'sports_daily_report_time', 'setting_value' => '06:30', 'description' => 'Daily sports report time (Africa/Kigali)', 'is_sensitive' => false, 'created_at' => $now, 'updated_at' => $now],
                ['setting_key' => 'sports_virtual_betting_enabled', 'setting_value' => 'true', 'description' => 'Enable virtual paper betting simulator', 'is_sensitive' => false, 'created_at' => $now, 'updated_at' => $now],
                ['setting_key' => 'sports_real_money_betting_enabled', 'setting_value' => 'false', 'description' => 'Hard lock preventing real-money betting', 'is_sensitive' => true, 'created_at' => $now, 'updated_at' => $now],
            ]);
        }
    }

    public function down(): void
    {
        foreach ([
            'sports_api_usage',
            'sports_agent_logs',
            'sports_agent_tasks',
            'sports_virtual_bets',
            'sports_virtual_bankrolls',
            'sports_backtest_results',
            'sports_backtest_runs',
            'sports_model_metrics',
            'sports_model_versions',
            'sports_ai_models',
            'sports_daily_reports',
            'sports_prediction_results',
            'sports_prediction_evidence',
            'sports_prediction_versions',
            'sports_predictions',
            'sports_odds_history',
            'sports_odds',
            'sports_betting_markets',
            'sports_bookmakers',
            'sports_data_providers',
            'sports_head_to_head',
            'sports_lineups',
            'sports_injuries',
            'sports_player_statistics',
            'sports_team_statistics',
            'sports_results',
            'sports_fixtures',
            'sports_players',
            'sports_teams',
            'sports_seasons',
            'sports_competitions',
            'sports',
        ] as $table) {
            Schema::dropIfExists($table);
        }
    }
};
