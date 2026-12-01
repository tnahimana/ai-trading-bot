<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('backtest_runs', function (Blueprint $table) {
            $table->id();
            $table->foreignId('user_id')->nullable()->constrained()->nullOnDelete();
            $table->foreignId('strategy_id')->constrained()->cascadeOnDelete();
            $table->foreignId('trading_pair_id')->constrained()->cascadeOnDelete();
            $table->string('timeframe', 16);
            $table->timestamp('start_date');
            $table->timestamp('end_date');
            $table->decimal('initial_capital', 24, 10)->default(10000);
            $table->decimal('fee_rate', 10, 6)->default(0.001000);
            $table->decimal('slippage_bps', 10, 4)->default(5.0000);
            $table->json('parameters')->nullable();
            $table->string('status', 32)->default('queued'); // queued, running, completed, failed, rejected
            $table->text('error_message')->nullable();
            $table->timestamps();
        });

        Schema::create('backtest_results', function (Blueprint $table) {
            $table->id();
            $table->foreignId('backtest_run_id')->unique()->constrained()->cascadeOnDelete();
            $table->decimal('gross_profit', 24, 10);
            $table->decimal('net_profit', 24, 10);
            $table->decimal('roi_pct', 10, 4);
            $table->decimal('annualized_return_pct', 10, 4);
            $table->decimal('max_drawdown_pct', 10, 4);
            $table->decimal('sharpe_ratio', 10, 4);
            $table->decimal('sortino_ratio', 10, 4);
            $table->decimal('calmar_ratio', 10, 4);
            $table->decimal('profit_factor', 10, 4);
            $table->decimal('win_rate_pct', 10, 4);
            $table->unsignedInteger('total_trades');
            $table->decimal('total_fees', 24, 10);
            $table->unsignedSmallInteger('max_consecutive_losses')->default(0);
            $table->boolean('passed_validation')->default(false);
            $table->json('equity_curve')->nullable();
            $table->json('benchmark_comparison')->nullable();
            $table->json('monte_carlo_summary')->nullable();
            $table->timestamps();
        });

        Schema::create('sentiment_records', function (Blueprint $table) {
            $table->id();
            $table->string('asset_symbol', 16);
            $table->string('source', 64);
            $table->string('title', 255);
            $table->decimal('sentiment_score', 6, 4); // -1.0000 to +1.0000
            $table->decimal('confidence', 6, 4);
            $table->text('summary')->nullable();
            $table->boolean('is_untrusted_sanitized')->default(true);
            $table->timestamp('published_at');
            $table->timestamps();

            $table->index(['asset_symbol', 'published_at']);
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('sentiment_records');
        Schema::dropIfExists('backtest_results');
        Schema::dropIfExists('backtest_runs');
    }
};
