<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        if (! Schema::hasTable('ai_agents')) {
            Schema::create('ai_agents', function (Blueprint $table) {
                $table->id();
                $table->string('code', 64)->unique();
                $table->string('name', 120);
                $table->string('role', 120);
                $table->string('version', 32)->default('4.0.0');
                $table->boolean('is_enabled')->default(true);
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('agent_instances')) {
            Schema::create('agent_instances', function (Blueprint $table) {
                $table->id();
                $table->string('instance_uid', 64)->unique();
                $table->string('agent_code', 64)->index();
                $table->string('trading_mode', 24)->default('paper');
                $table->string('market_scope', 24)->default('multi'); // multi | forex | crypto
                $table->string('status', 24)->default('running');
                $table->timestamp('started_at')->nullable();
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('agent_tasks')) {
            Schema::create('agent_tasks', function (Blueprint $table) {
                $table->id();
                $table->string('task_uid', 64)->unique();
                $table->string('agent_code', 64)->index();
                $table->string('task_type', 64);
                $table->string('status', 24)->default('pending');
                $table->timestamp('scheduled_at')->nullable();
                $table->timestamp('completed_at')->nullable();
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('agent_health')) {
            Schema::create('agent_health', function (Blueprint $table) {
                $table->id();
                $table->string('agent_code', 64)->unique();
                $table->string('status', 24)->default('healthy');
                $table->string('trading_mode', 24)->default('paper');
                $table->timestamp('last_heartbeat_at')->nullable();
                $table->timestamp('next_scheduled_at')->nullable();
                $table->unsignedInteger('error_count')->default(0);
                $table->json('details')->nullable();
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('agent_analysis')) {
            Schema::create('agent_analysis', function (Blueprint $table) {
                $table->id();
                $table->string('symbol', 32)->index();
                $table->string('market_type', 16)->index();
                $table->string('agent_code', 64)->index();
                $table->string('bias', 16)->default('neutral');
                $table->decimal('confidence', 6, 4)->default(0.5000);
                $table->text('summary');
                $table->json('metrics')->nullable();
                $table->timestamp('analyzed_at')->index();
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('agent_market_observations')) {
            Schema::create('agent_market_observations', function (Blueprint $table) {
                $table->id();
                $table->string('symbol', 32)->index();
                $table->string('market_type', 16);
                $table->string('regime', 48);
                $table->decimal('price', 18, 6);
                $table->decimal('spread_bps', 10, 4)->default(0);
                $table->string('source', 48)->default('market_feed');
                $table->timestamp('observed_at')->index();
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('agent_decisions')) {
            Schema::create('agent_decisions', function (Blueprint $table) {
                $table->id();
                $table->string('decision_id', 64)->unique();
                $table->string('instrument', 32)->index();
                $table->string('market_type', 16)->index();
                $table->string('broker', 48);
                $table->string('strategy_identifier', 64);
                $table->string('trading_direction', 24);
                $table->string('market_regime', 48);
                $table->decimal('opportunity_score', 6, 2)->default(0);
                $table->decimal('calibrated_probability', 6, 4)->default(0);
                $table->decimal('expected_net_return', 16, 6)->default(0);
                $table->decimal('estimated_trading_costs', 16, 6)->default(0);
                $table->decimal('estimated_downside', 16, 6)->default(0);
                $table->decimal('position_size_proposal', 18, 6)->default(0);
                $table->boolean('risk_approved')->default(false);
                $table->string('trading_mode', 24)->default('paper');
                $table->text('decision_explanation');
                $table->timestamp('decision_timestamp')->index();
                $table->timestamp('signal_expiration_timestamp')->nullable();
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('agent_decision_evidence')) {
            Schema::create('agent_decision_evidence', function (Blueprint $table) {
                $table->id();
                $table->string('decision_id', 64)->index();
                $table->string('evidence_type', 16); // supporting | conflicting
                $table->string('agent_code', 64);
                $table->text('statement');
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('agent_memory')) {
            Schema::create('agent_memory', function (Blueprint $table) {
                $table->id();
                $table->string('memory_type', 32)->index(); // observation | verified_finding | mistake
                $table->string('symbol', 32)->nullable()->index();
                $table->boolean('is_verified')->default(false);
                $table->string('provenance', 64)->default('nexus_alpha');
                $table->string('strategy_version', 32)->nullable();
                $table->string('model_version', 32)->nullable();
                $table->json('payload');
                $table->timestamp('recorded_at')->index();
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('agent_predictions')) {
            Schema::create('agent_predictions', function (Blueprint $table) {
                $table->id();
                $table->string('decision_id', 64)->index();
                $table->string('model_version', 48);
                $table->decimal('calibrated_probability', 6, 4);
                $table->decimal('expected_gross_return', 16, 6);
                $table->decimal('expected_net_return', 16, 6);
                $table->decimal('prediction_uncertainty', 6, 4);
                $table->decimal('realized_net_return', 16, 6)->nullable();
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('agent_opportunities')) {
            Schema::create('agent_opportunities', function (Blueprint $table) {
                $table->id();
                $table->string('symbol', 32)->index();
                $table->string('market_type', 16);
                $table->string('strategy_identifier', 64);
                $table->decimal('opportunity_score', 6, 2);
                $table->string('status', 24)->default('discovered'); // discovered | approved | waiting | rejected | executed
                $table->timestamp('discovered_at')->index();
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('agent_rejected_signals')) {
            Schema::create('agent_rejected_signals', function (Blueprint $table) {
                $table->id();
                $table->string('symbol', 32)->index();
                $table->string('market_type', 16);
                $table->string('strategy_identifier', 64);
                $table->string('rejection_category', 64);
                $table->text('reason');
                $table->timestamp('rejected_at')->index();
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('agent_learning_events')) {
            Schema::create('agent_learning_events', function (Blueprint $table) {
                $table->id();
                $table->string('decision_id', 64)->nullable()->index();
                $table->string('symbol', 32)->index();
                $table->decimal('expected_net_usd', 16, 2)->default(0);
                $table->decimal('realized_net_usd', 16, 2)->default(0);
                $table->decimal('mfe_usd', 16, 2)->default(0);
                $table->decimal('mae_usd', 16, 2)->default(0);
                $table->text('recommendation');
                $table->boolean('auto_deployed')->default(false);
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('agent_performance')) {
            Schema::create('agent_performance', function (Blueprint $table) {
                $table->id();
                $table->string('market_type', 16)->index();
                $table->string('trading_mode', 24)->default('paper');
                $table->date('period_date')->index();
                $table->unsignedInteger('trades_count')->default(0);
                $table->decimal('net_pnl_usd', 16, 2)->default(0);
                $table->decimal('total_costs_usd', 16, 2)->default(0);
                $table->decimal('ai_api_cost_usd', 12, 4)->default(0);
                $table->decimal('max_drawdown_pct', 6, 2)->default(0);
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('agent_configuration_versions')) {
            Schema::create('agent_configuration_versions', function (Blueprint $table) {
                $table->id();
                $table->string('version_tag', 48)->unique();
                $table->unsignedBigInteger('updated_by_user_id')->nullable();
                $table->json('config_snapshot');
                $table->boolean('is_active')->default(true);
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('agent_execution_logs')) {
            Schema::create('agent_execution_logs', function (Blueprint $table) {
                $table->id();
                $table->string('client_order_id', 64)->unique();
                $table->string('decision_id', 64)->index();
                $table->string('broker', 48);
                $table->string('trading_mode', 24)->default('paper');
                $table->string('status', 32);
                $table->decimal('filled_qty', 18, 6)->default(0);
                $table->decimal('avg_fill_price', 18, 6)->default(0);
                $table->decimal('commission_usd', 16, 4)->default(0);
                $table->text('message')->nullable();
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('agent_cost_tracking')) {
            Schema::create('agent_cost_tracking', function (Blueprint $table) {
                $table->id();
                $table->date('usage_date')->unique();
                $table->string('provider', 48)->default('quant_baseline');
                $table->unsignedBigInteger('tokens_used')->default(0);
                $table->decimal('estimated_cost_usd', 12, 4)->default(0);
                $table->decimal('daily_budget_usd', 12, 4)->default(2.0000);
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('strategy_research_runs')) {
            Schema::create('strategy_research_runs', function (Blueprint $table) {
                $table->id();
                $table->string('strategy_identifier', 64)->index();
                $table->string('symbol', 32);
                $table->string('market_type', 16);
                $table->decimal('oos_net_profit_usd', 16, 2)->default(0);
                $table->decimal('profit_factor', 8, 3)->default(0);
                $table->decimal('sharpe_ratio', 8, 3)->default(0);
                $table->decimal('max_drawdown_pct', 6, 2)->default(0);
                $table->boolean('passed_validation')->default(false);
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('shadow_trading_results')) {
            Schema::create('shadow_trading_results', function (Blueprint $table) {
                $table->id();
                $table->string('symbol', 32)->index();
                $table->string('market_type', 16);
                $table->string('rejection_category', 64);
                $table->decimal('hypothetical_net_usd', 16, 2)->default(0);
                $table->timestamp('evaluated_at')->index();
                $table->timestamps();
            });
        }

        $now = now();
        $agents = [
            ['nexus_alpha', 'NEXUS ALPHA Orchestrator', 'Central Multi-Agent Coordinator'],
            ['market_intelligence', 'Market Intelligence Agent', 'Regime, Liquidity & Session Analysis'],
            ['technical_analysis', 'Technical Analysis Agent', 'Indicators & Multi-Timeframe Structure'],
            ['fundamental_analysis', 'Fundamental Analysis Agent', 'Economic Calendar & Macro Risks'],
            ['sentiment_intelligence', 'Sentiment Intelligence Agent', 'Sanitized News & Fear/Greed'],
            ['quantitative_prediction', 'Quantitative Prediction Agent', 'Calibrated Return & Uncertainty Estimation'],
            ['strategy_selection', 'Strategy Selection Agent', 'Adaptive Regime-Strategy Mapping'],
            ['opportunity_discovery', 'Opportunity Discovery Agent', 'Cross-Market Instrument Scanner'],
            ['trade_timing', 'Trade Timing Agent', 'Entry Timing & Anti-Spike Filter'],
            ['portfolio_intelligence', 'Portfolio Intelligence Agent', 'Exposure & Correlation Analysis'],
            ['risk_intelligence', 'Risk Intelligence Agent', 'Deterministic Risk Guard Interface'],
            ['performance_learning', 'Performance Learning Agent', 'Post-Trade Attribution & Shadow Review'],
        ];

        $agentRows = array_map(fn ($a) => [
            'code' => $a[0],
            'name' => $a[1],
            'role' => $a[2],
            'version' => '4.0.0',
            'is_enabled' => true,
            'created_at' => $now,
            'updated_at' => $now,
        ], $agents);
        DB::table('ai_agents')->insertOrIgnore($agentRows);

        DB::table('agent_health')->insertOrIgnore([
            'agent_code' => 'nexus_alpha',
            'status' => 'healthy',
            'trading_mode' => 'paper',
            'last_heartbeat_at' => $now,
            'next_scheduled_at' => $now->copy()->addSeconds(60),
            'error_count' => 0,
            'details' => json_encode(['global_live_trading_enabled' => false]),
            'created_at' => $now,
            'updated_at' => $now,
        ]);

        if (Schema::hasTable('bot_settings')) {
            DB::table('bot_settings')->insertOrIgnore([
                ['setting_key' => 'nexus_alpha_enabled', 'setting_value' => 'true', 'description' => 'Enable NEXUS ALPHA autonomous agent', 'is_sensitive' => false, 'created_at' => $now, 'updated_at' => $now],
                ['setting_key' => 'nexus_alpha_mode', 'setting_value' => 'paper', 'description' => 'NEXUS ALPHA mode (paper/observation)', 'is_sensitive' => false, 'created_at' => $now, 'updated_at' => $now],
                ['setting_key' => 'nexus_alpha_market_scope', 'setting_value' => 'multi', 'description' => 'NEXUS ALPHA market scope (multi/forex/crypto)', 'is_sensitive' => false, 'created_at' => $now, 'updated_at' => $now],
                ['setting_key' => 'nexus_alpha_auto_execution', 'setting_value' => 'true', 'description' => 'Enable autonomous paper execution', 'is_sensitive' => false, 'created_at' => $now, 'updated_at' => $now],
                ['setting_key' => 'nexus_alpha_experimental_entry_score', 'setting_value' => '75', 'description' => 'Minimum experimental opportunity score', 'is_sensitive' => false, 'created_at' => $now, 'updated_at' => $now],
            ]);
        }
    }

    public function down(): void
    {
        foreach ([
            'shadow_trading_results',
            'strategy_research_runs',
            'agent_cost_tracking',
            'agent_execution_logs',
            'agent_configuration_versions',
            'agent_performance',
            'agent_learning_events',
            'agent_rejected_signals',
            'agent_opportunities',
            'agent_predictions',
            'agent_memory',
            'agent_decision_evidence',
            'agent_decisions',
            'agent_market_observations',
            'agent_analysis',
            'agent_health',
            'agent_tasks',
            'agent_instances',
            'ai_agents',
        ] as $table) {
            Schema::dropIfExists($table);
        }
    }
};
