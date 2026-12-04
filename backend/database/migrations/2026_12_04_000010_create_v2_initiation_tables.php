<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('autonomous_scan_runs', function (Blueprint $table) {
            $table->id();
            $table->string('trading_mode', 16)->default('paper');
            $table->unsignedInteger('monitored_pairs')->default(0);
            $table->unsignedInteger('opportunities_discovered')->default(0);
            $table->unsignedInteger('opportunities_waiting')->default(0);
            $table->unsignedInteger('opportunities_approved')->default(0);
            $table->unsignedInteger('opportunities_rejected')->default(0);
            $table->unsignedInteger('orders_executed')->default(0);
            $table->string('worker_status', 32)->default('healthy');
            $table->timestamp('scanned_at');
            $table->timestamp('next_scan_at')->nullable();
            $table->timestamps();
        });

        Schema::create('signal_rejections', function (Blueprint $table) {
            $table->id();
            $table->string('symbol', 24);
            $table->string('strategy_code', 64);
            $table->string('market_regime', 32);
            $table->decimal('opportunity_score', 6, 2)->default(0);
            $table->decimal('ai_probability', 6, 4)->default(0);
            $table->decimal('expected_net_return', 10, 6)->default(0);
            $table->string('entry_state', 32)->default('REJECTED');
            $table->string('rejection_code', 64);
            $table->string('rejection_reason', 255);
            $table->decimal('threshold_value', 10, 4)->nullable();
            $table->decimal('observed_value', 10, 4)->nullable();
            $table->decimal('shadow_hypothetical_pnl_pct', 10, 4)->nullable();
            $table->decimal('shadow_mfe_pct', 10, 4)->nullable();
            $table->decimal('shadow_mae_pct', 10, 4)->nullable();
            $table->timestamp('evaluated_at');
            $table->timestamps();
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('signal_rejections');
        Schema::dropIfExists('autonomous_scan_runs');
    }
};
