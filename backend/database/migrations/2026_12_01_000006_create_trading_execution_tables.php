<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('trading_signals', function (Blueprint $table) {
            $table->id();
            $table->string('idempotency_key', 64)->unique();
            $table->foreignId('trading_pair_id')->constrained()->cascadeOnDelete();
            $table->foreignId('strategy_id')->constrained()->cascadeOnDelete();
            $table->foreignId('model_version_id')->nullable()->constrained()->nullOnDelete();
            $table->string('trading_mode', 16); // paper, testnet, live
            $table->string('signal', 16);       // BUY, SELL, HOLD
            $table->string('market_regime', 32);
            $table->decimal('confidence', 8, 6);
            $table->decimal('expected_net_return', 12, 6);
            $table->decimal('estimated_downside_risk', 12, 6);
            $table->decimal('entry_price', 24, 10);
            $table->decimal('stop_loss_price', 24, 10);
            $table->decimal('take_profit_price', 24, 10);
            $table->decimal('suggested_position_size', 24, 10);
            $table->json('technical_indicators');
            $table->text('explanation');
            $table->string('status', 32)->default('pending'); // pending, approved, rejected, executed, expired
            $table->text('rejection_reason')->nullable();
            $table->timestamp('expires_at');
            $table->timestamps();

            $table->index(['trading_pair_id', 'status', 'created_at']);
        });

        Schema::create('trade_orders', function (Blueprint $table) {
            $table->id();
            $table->string('client_order_id', 64)->unique(); // Prevents duplicate order submission
            $table->string('exchange_order_id', 64)->nullable()->index();
            $table->foreignId('exchange_account_id')->constrained()->cascadeOnDelete();
            $table->foreignId('trading_pair_id')->constrained()->cascadeOnDelete();
            $table->foreignId('trading_signal_id')->nullable()->constrained()->nullOnDelete();
            $table->string('trading_mode', 16);
            $table->string('side', 8);         // BUY, SELL
            $table->string('order_type', 24);  // MARKET, LIMIT, STOP_LOSS_LIMIT, TAKE_PROFIT_LIMIT
            $table->string('status', 24)->default('new'); // new, partially_filled, filled, canceled, rejected, expired
            $table->decimal('requested_qty', 24, 10);
            $table->decimal('filled_qty', 24, 10)->default(0);
            $table->decimal('limit_price', 24, 10)->nullable();
            $table->decimal('stop_price', 24, 10)->nullable();
            $table->decimal('avg_fill_price', 24, 10)->nullable();
            $table->decimal('total_fee', 24, 10)->default(0);
            $table->string('fee_asset', 16)->nullable();
            $table->json('exchange_response')->nullable();
            $table->timestamp('submitted_at')->nullable();
            $table->timestamp('reconciled_at')->nullable();
            $table->timestamps();

            $table->index(['trading_mode', 'status', 'created_at']);
        });

        Schema::create('order_fills', function (Blueprint $table) {
            $table->id();
            $table->foreignId('trade_order_id')->constrained()->cascadeOnDelete();
            $table->string('exchange_trade_id', 64);
            $table->decimal('price', 24, 10);
            $table->decimal('qty', 24, 10);
            $table->decimal('commission', 24, 10)->default(0);
            $table->string('commission_asset', 16)->nullable();
            $table->timestamp('filled_at');

            $table->unique(['trade_order_id', 'exchange_trade_id']);
        });

        Schema::create('positions', function (Blueprint $table) {
            $table->id();
            $table->foreignId('exchange_account_id')->constrained()->cascadeOnDelete();
            $table->foreignId('trading_pair_id')->constrained()->cascadeOnDelete();
            $table->foreignId('strategy_id')->nullable()->constrained()->nullOnDelete();
            $table->string('trading_mode', 16);
            $table->string('status', 16)->default('open'); // open, closed
            $table->decimal('quantity', 24, 10);
            $table->decimal('entry_price', 24, 10);
            $table->decimal('current_price', 24, 10);
            $table->decimal('stop_loss_price', 24, 10);
            $table->decimal('take_profit_price', 24, 10);
            $table->decimal('trailing_stop_price', 24, 10)->nullable();
            $table->decimal('unrealized_pnl', 24, 10)->default(0);
            $table->decimal('realized_pnl', 24, 10)->default(0);
            $table->decimal('fees_paid', 24, 10)->default(0);
            $table->timestamp('opened_at');
            $table->timestamp('closed_at')->nullable();
            $table->timestamps();

            $table->index(['trading_mode', 'status']);
        });

        Schema::create('trades', function (Blueprint $table) {
            $table->id();
            $table->foreignId('position_id')->constrained()->cascadeOnDelete();
            $table->foreignId('trading_pair_id')->constrained()->cascadeOnDelete();
            $table->foreignId('strategy_id')->nullable()->constrained()->nullOnDelete();
            $table->string('trading_mode', 16);
            $table->decimal('entry_price', 24, 10);
            $table->decimal('exit_price', 24, 10);
            $table->decimal('quantity', 24, 10);
            $table->decimal('gross_pnl', 24, 10);
            $table->decimal('total_fees', 24, 10);
            $table->decimal('net_pnl', 24, 10);
            $table->decimal('return_pct', 10, 4);
            $table->string('exit_reason', 64); // take_profit, stop_loss, trailing_stop, signal_exit, emergency_stop
            $table->timestamp('opened_at');
            $table->timestamp('closed_at');
            $table->timestamps();

            $table->index(['trading_mode', 'closed_at']);
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('trades');
        Schema::dropIfExists('positions');
        Schema::dropIfExists('order_fills');
        Schema::dropIfExists('trade_orders');
        Schema::dropIfExists('trading_signals');
    }
};
