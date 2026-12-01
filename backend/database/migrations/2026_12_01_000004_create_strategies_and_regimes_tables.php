<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('strategies', function (Blueprint $table) {
            $table->id();
            $table->string('code', 64)->unique(); // trend_following, mean_reversion, breakout, ai_swing, adaptive
            $table->string('name', 128);
            $table->text('description')->nullable();
            $table->string('timeframe', 16)->default('1h');
            $table->json('allowed_regimes')->nullable();
            $table->boolean('is_enabled')->default(true);
            $table->boolean('is_live_authorized')->default(false);
            $table->timestamps();
        });

        Schema::create('strategy_parameters', function (Blueprint $table) {
            $table->id();
            $table->foreignId('strategy_id')->constrained()->cascadeOnDelete();
            $table->string('param_key', 64);
            $table->string('param_value', 255);
            $table->string('value_type', 16)->default('string'); // int, decimal, bool, string, json
            $table->timestamps();

            $table->unique(['strategy_id', 'param_key']);
        });

        Schema::create('market_regimes', function (Blueprint $table) {
            $table->id();
            $table->foreignId('trading_pair_id')->constrained()->cascadeOnDelete();
            $table->string('timeframe', 16);
            $table->string('regime', 32); // strong_bull, weak_bull, strong_bear, sideways, high_volatility, low_liquidity, abnormal
            $table->decimal('confidence', 8, 6);
            $table->decimal('volatility_score', 12, 6)->default(0);
            $table->decimal('trend_strength', 12, 6)->default(0);
            $table->json('diagnostics')->nullable();
            $table->timestamp('detected_at');

            $table->index(['trading_pair_id', 'timeframe', 'detected_at'], 'regimes_pair_tf_time_idx');
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('market_regimes');
        Schema::dropIfExists('strategy_parameters');
        Schema::dropIfExists('strategies');
    }
};
