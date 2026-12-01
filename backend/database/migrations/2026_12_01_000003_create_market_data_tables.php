<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('trading_pairs', function (Blueprint $table) {
            $table->id();
            $table->string('symbol', 32)->unique();          // e.g. BTC/USDT
            $table->string('exchange_symbol', 32)->unique(); // e.g. BTCUSDT
            $table->string('base_asset', 16);
            $table->string('quote_asset', 16);
            $table->decimal('min_qty', 24, 10)->default(0);
            $table->decimal('max_qty', 24, 10)->default(0);
            $table->decimal('step_size', 24, 10)->default(0);
            $table->decimal('tick_size', 24, 10)->default(0);
            $table->decimal('min_notional', 24, 10)->default(10);
            $table->decimal('maker_fee_rate', 10, 6)->default(0.001000);
            $table->decimal('taker_fee_rate', 10, 6)->default(0.001000);
            $table->boolean('is_active')->default(true);
            $table->timestamps();

            $table->index(['is_active', 'quote_asset']);
        });

        Schema::create('market_candles', function (Blueprint $table) {
            $table->id();
            $table->foreignId('trading_pair_id')->constrained()->cascadeOnDelete();
            $table->string('timeframe', 8); // 1m, 5m, 15m, 1h, 4h, 1d
            $table->timestamp('open_time');
            $table->decimal('open', 24, 10);
            $table->decimal('high', 24, 10);
            $table->decimal('low', 24, 10);
            $table->decimal('close', 24, 10);
            $table->decimal('volume', 24, 10);
            $table->decimal('quote_volume', 24, 10)->default(0);
            $table->unsignedInteger('trades_count')->default(0);

            $table->unique(['trading_pair_id', 'timeframe', 'open_time'], 'candles_pair_tf_time_unique');
            $table->index(['timeframe', 'open_time']);
        });

        Schema::create('market_snapshots', function (Blueprint $table) {
            $table->id();
            $table->foreignId('trading_pair_id')->constrained()->cascadeOnDelete();
            $table->decimal('last_price', 24, 10);
            $table->decimal('bid_price', 24, 10);
            $table->decimal('ask_price', 24, 10);
            $table->decimal('spread_bps', 12, 4);
            $table->decimal('volume_24h', 24, 10);
            $table->decimal('orderbook_imbalance', 10, 6)->default(0);
            $table->timestamp('captured_at');

            $table->index(['trading_pair_id', 'captured_at']);
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('market_snapshots');
        Schema::dropIfExists('market_candles');
        Schema::dropIfExists('trading_pairs');
    }
};
