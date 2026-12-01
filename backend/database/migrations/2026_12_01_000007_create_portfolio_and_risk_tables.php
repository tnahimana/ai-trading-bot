<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('portfolio_snapshots', function (Blueprint $table) {
            $table->id();
            $table->foreignId('exchange_account_id')->constrained()->cascadeOnDelete();
            $table->string('trading_mode', 16);
            $table->decimal('total_equity_usdt', 24, 10);
            $table->decimal('available_balance_usdt', 24, 10);
            $table->decimal('allocated_balance_usdt', 24, 10);
            $table->decimal('unrealized_pnl', 24, 10)->default(0);
            $table->decimal('realized_pnl_cumulative', 24, 10)->default(0);
            $table->decimal('drawdown_pct', 10, 4)->default(0);
            $table->timestamp('captured_at');

            $table->index(['trading_mode', 'captured_at']);
        });

        Schema::create('performance_metrics', function (Blueprint $table) {
            $table->id();
            $table->string('trading_mode', 16);
            $table->foreignId('strategy_id')->nullable()->constrained()->nullOnDelete();
            $table->string('period', 16); // daily, weekly, monthly, all_time
            $table->decimal('net_profit', 24, 10)->default(0);
            $table->decimal('roi_pct', 10, 4)->default(0);
            $table->decimal('sharpe_ratio', 10, 4)->default(0);
            $table->decimal('sortino_ratio', 10, 4)->default(0);
            $table->decimal('calmar_ratio', 10, 4)->default(0);
            $table->decimal('max_drawdown_pct', 10, 4)->default(0);
            $table->decimal('profit_factor', 10, 4)->default(0);
            $table->decimal('win_rate_pct', 10, 4)->default(0);
            $table->unsignedInteger('total_trades')->default(0);
            $table->decimal('total_fees', 24, 10)->default(0);
            $table->timestamp('calculated_at');

            $table->index(['trading_mode', 'period', 'calculated_at'], 'perf_mode_period_time_idx');
        });

        Schema::create('risk_settings', function (Blueprint $table) {
            $table->id();
            $table->string('profile_name', 64)->unique()->default('default_conservative');
            $table->decimal('risk_per_trade_pct', 8, 4)->default(0.5000);         // 0.5%
            $table->decimal('max_risk_per_trade_pct', 8, 4)->default(1.0000);     // 1.0%
            $table->decimal('max_daily_loss_pct', 8, 4)->default(2.0000);         // 2.0%
            $table->decimal('max_weekly_loss_pct', 8, 4)->default(5.0000);        // 5.0%
            $table->decimal('max_portfolio_drawdown_pct', 8, 4)->default(10.0000); // 10.0%
            $table->unsignedSmallInteger('max_simultaneous_positions')->default(3);
            $table->decimal('max_asset_allocation_pct', 8, 4)->default(20.0000);  // 20.0%
            $table->decimal('min_reward_to_risk_ratio', 8, 4)->default(2.0000);   // 2:1
            $table->unsignedSmallInteger('consecutive_loss_limit')->default(3);
            $table->unsignedInteger('cooldown_minutes')->default(240);
            $table->unsignedInteger('stale_data_max_seconds')->default(15);
            $table->boolean('emergency_stop_active')->default(false);
            $table->boolean('is_active')->default(true);
            $table->timestamps();
        });

        Schema::create('risk_events', function (Blueprint $table) {
            $table->id();
            $table->string('event_type', 64); // daily_loss_limit, drawdown_circuit_breaker, stale_data, abnormal_price, emergency_stop
            $table->string('severity', 16);   // info, warning, critical
            $table->string('trading_mode', 16);
            $table->text('message');
            $table->json('context')->nullable();
            $table->boolean('acknowledged')->default(false);
            $table->foreignId('acknowledged_by')->nullable()->constrained('users')->nullOnDelete();
            $table->timestamp('occurred_at');

            $table->index(['severity', 'acknowledged', 'occurred_at']);
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('risk_events');
        Schema::dropIfExists('risk_settings');
        Schema::dropIfExists('performance_metrics');
        Schema::dropIfExists('portfolio_snapshots');
    }
};
