<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        if (! Schema::hasTable('trading_markets')) {
            Schema::create('trading_markets', function (Blueprint $table) {
                $table->id();
                $table->string('code', 32)->unique();
                $table->string('name', 100);
                $table->string('trading_mode', 24)->default('paper');
                $table->boolean('is_enabled')->default(true);
                $table->boolean('live_trading_enabled')->default(false);
                $table->decimal('paper_balance_usd', 16, 2)->default(1000.00);
                $table->unsignedInteger('max_open_positions')->default(2);
                $table->decimal('max_effective_leverage', 8, 2)->default(1.00);
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('trading_brokers')) {
            Schema::create('trading_brokers', function (Blueprint $table) {
                $table->id();
                $table->string('code', 48)->unique();
                $table->string('name', 120);
                $table->string('market_code', 32)->index();
                $table->string('environment', 24)->default('paper');
                $table->boolean('is_active')->default(true);
                $table->boolean('live_authorized')->default(false);
                $table->json('capabilities')->nullable();
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('trading_instruments')) {
            Schema::create('trading_instruments', function (Blueprint $table) {
                $table->id();
                $table->string('symbol', 32)->unique();
                $table->string('market_code', 32)->index();
                $table->string('base_currency', 12);
                $table->string('quote_currency', 12);
                $table->decimal('pip_size', 12, 8)->default(0.00010000);
                $table->decimal('tick_size', 12, 8)->default(0.00001000);
                $table->unsignedInteger('contract_size')->default(100000);
                $table->decimal('min_qty', 16, 4)->default(0.0100);
                $table->decimal('qty_step', 16, 4)->default(0.0100);
                $table->decimal('commission_bps', 8, 4)->default(0.3500);
                $table->decimal('financing_rate_daily', 10, 6)->default(0.000150);
                $table->boolean('supports_short')->default(true);
                $table->boolean('is_active')->default(true);
                $table->decimal('last_bid', 16, 6)->nullable();
                $table->decimal('last_ask', 16, 6)->nullable();
                $table->decimal('spread_pips', 8, 2)->nullable();
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('economic_events')) {
            Schema::create('economic_events', function (Blueprint $table) {
                $table->id();
                $table->string('event_uid', 80)->unique();
                $table->string('currency', 12)->index();
                $table->string('title', 200);
                $table->string('impact', 16)->index(); // low, medium, high
                $table->timestamp('scheduled_utc')->index();
                $table->timestamp('published_utc')->nullable()->index();
                $table->string('forecast_value', 64)->nullable();
                $table->string('previous_value', 64)->nullable();
                $table->string('actual_value', 64)->nullable();
                $table->unsignedInteger('blackout_before_minutes')->default(30);
                $table->unsignedInteger('blackout_after_minutes')->default(30);
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('currency_exposures')) {
            Schema::create('currency_exposures', function (Blueprint $table) {
                $table->id();
                $table->string('currency', 12)->unique();
                $table->decimal('net_exposure_usd', 16, 2)->default(0.00);
                $table->decimal('exposure_pct_equity', 8, 2)->default(0.00);
                $table->decimal('strength_score', 6, 2)->default(50.00);
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('capital_allocations')) {
            Schema::create('capital_allocations', function (Blueprint $table) {
                $table->id();
                $table->string('market_code', 32)->unique();
                $table->string('allocation_mode', 32)->default('equal');
                $table->decimal('allocated_usd', 16, 2)->default(1000.00);
                $table->decimal('target_weight', 6, 4)->default(0.5000);
                $table->decimal('realized_pnl_usd', 16, 2)->default(0.00);
                $table->timestamps();
            });
        }

        if (! Schema::hasTable('paper_trading_accounts')) {
            Schema::create('paper_trading_accounts', function (Blueprint $table) {
                $table->id();
                $table->string('market_code', 32)->unique();
                $table->string('account_name', 80);
                $table->decimal('initial_balance_usd', 16, 2)->default(1000.00);
                $table->decimal('available_balance_usd', 16, 2)->default(1000.00);
                $table->decimal('equity_usd', 16, 2)->default(1000.00);
                $table->decimal('realized_pnl_usd', 16, 2)->default(0.00);
                $table->decimal('unrealized_pnl_usd', 16, 2)->default(0.00);
                $table->decimal('max_drawdown_pct', 6, 2)->default(0.00);
                $table->timestamps();
            });
        }

        $now = now();

        DB::table('trading_markets')->insertOrIgnore([
            [
                'code' => 'crypto',
                'name' => 'Binance Spot Crypto',
                'trading_mode' => 'paper',
                'is_enabled' => true,
                'live_trading_enabled' => false,
                'paper_balance_usd' => 1000.00,
                'max_open_positions' => 2,
                'max_effective_leverage' => 1.00,
                'created_at' => $now,
                'updated_at' => $now,
            ],
            [
                'code' => 'forex',
                'name' => 'Major Forex Pairs',
                'trading_mode' => 'paper',
                'is_enabled' => true,
                'live_trading_enabled' => false,
                'paper_balance_usd' => 1000.00,
                'max_open_positions' => 2,
                'max_effective_leverage' => 1.00,
                'created_at' => $now,
                'updated_at' => $now,
            ],
        ]);

        DB::table('trading_brokers')->insertOrIgnore([
            [
                'code' => 'paper_sim',
                'name' => 'Nexus Paper Simulator',
                'market_code' => 'forex',
                'environment' => 'paper',
                'is_active' => true,
                'live_authorized' => false,
                'capabilities' => json_encode(['shorting' => true, 'sl_tp' => true]),
                'created_at' => $now,
                'updated_at' => $now,
            ],
            [
                'code' => 'oanda_practice',
                'name' => 'OANDA v20 Practice',
                'market_code' => 'forex',
                'environment' => 'demo',
                'is_active' => true,
                'live_authorized' => false,
                'capabilities' => json_encode(['shorting' => true, 'sl_tp' => true]),
                'created_at' => $now,
                'updated_at' => $now,
            ],
            [
                'code' => 'binance_spot_paper',
                'name' => 'Binance Spot Paper',
                'market_code' => 'crypto',
                'environment' => 'paper',
                'is_active' => true,
                'live_authorized' => false,
                'capabilities' => json_encode(['shorting' => false, 'sl_tp' => true]),
                'created_at' => $now,
                'updated_at' => $now,
            ],
        ]);

        $forexPairs = [
            ['EUR/USD', 'EUR', 'USD', 0.00010000, 0.00001000, 1.085000, 1.085120, 1.20],
            ['GBP/USD', 'GBP', 'USD', 0.00010000, 0.00001000, 1.268000, 1.268150, 1.50],
            ['USD/JPY', 'USD', 'JPY', 0.01000000, 0.00100000, 149.500000, 149.514000, 1.40],
            ['USD/CHF', 'USD', 'CHF', 0.00010000, 0.00001000, 0.882000, 0.882160, 1.60],
            ['AUD/USD', 'AUD', 'USD', 0.00010000, 0.00001000, 0.654000, 0.654140, 1.40],
            ['USD/CAD', 'USD', 'CAD', 0.00010000, 0.00001000, 1.392000, 1.392170, 1.70],
            ['NZD/USD', 'NZD', 'USD', 0.00010000, 0.00001000, 0.598000, 0.598180, 1.80],
        ];

        $instrumentRows = [];
        foreach ($forexPairs as [$symbol, $base, $quote, $pip, $tick, $bid, $ask, $spread]) {
            $instrumentRows[] = [
                'symbol' => $symbol,
                'market_code' => 'forex',
                'base_currency' => $base,
                'quote_currency' => $quote,
                'pip_size' => $pip,
                'tick_size' => $tick,
                'contract_size' => 100000,
                'min_qty' => 0.0100,
                'qty_step' => 0.0100,
                'commission_bps' => 0.3500,
                'financing_rate_daily' => 0.000150,
                'supports_short' => true,
                'is_active' => true,
                'last_bid' => $bid,
                'last_ask' => $ask,
                'spread_pips' => $spread,
                'created_at' => $now,
                'updated_at' => $now,
            ];
        }
        DB::table('trading_instruments')->insertOrIgnore($instrumentRows);

        DB::table('paper_trading_accounts')->insertOrIgnore([
            [
                'market_code' => 'forex',
                'account_name' => 'Forex Paper Portfolio',
                'initial_balance_usd' => 1000.00,
                'available_balance_usd' => 1000.00,
                'equity_usd' => 1000.00,
                'realized_pnl_usd' => 0.00,
                'unrealized_pnl_usd' => 0.00,
                'max_drawdown_pct' => 0.00,
                'created_at' => $now,
                'updated_at' => $now,
            ],
            [
                'market_code' => 'crypto',
                'account_name' => 'Crypto Paper Portfolio',
                'initial_balance_usd' => 1000.00,
                'available_balance_usd' => 1000.00,
                'equity_usd' => 1000.00,
                'realized_pnl_usd' => 0.00,
                'unrealized_pnl_usd' => 0.00,
                'max_drawdown_pct' => 0.00,
                'created_at' => $now,
                'updated_at' => $now,
            ],
        ]);

        DB::table('capital_allocations')->insertOrIgnore([
            [
                'market_code' => 'forex',
                'allocation_mode' => 'equal',
                'allocated_usd' => 1000.00,
                'target_weight' => 0.5000,
                'realized_pnl_usd' => 0.00,
                'created_at' => $now,
                'updated_at' => $now,
            ],
            [
                'market_code' => 'crypto',
                'allocation_mode' => 'equal',
                'allocated_usd' => 1000.00,
                'target_weight' => 0.5000,
                'realized_pnl_usd' => 0.00,
                'created_at' => $now,
                'updated_at' => $now,
            ],
        ]);

        $currencies = ['USD', 'EUR', 'GBP', 'JPY', 'CHF', 'AUD', 'CAD', 'NZD'];
        $exposureRows = array_map(fn (string $ccy) => [
            'currency' => $ccy,
            'net_exposure_usd' => 0.00,
            'exposure_pct_equity' => 0.00,
            'strength_score' => 50.00,
            'created_at' => $now,
            'updated_at' => $now,
        ], $currencies);
        DB::table('currency_exposures')->insertOrIgnore($exposureRows);

        if (Schema::hasTable('bot_settings')) {
            DB::table('bot_settings')->insertOrIgnore([
                ['setting_key' => 'forex_trading_enabled', 'setting_value' => 'true', 'description' => 'Enable autonomous Forex paper trading', 'is_sensitive' => false, 'created_at' => $now, 'updated_at' => $now],
                ['setting_key' => 'forex_trading_mode', 'setting_value' => 'paper', 'description' => 'Forex execution mode (paper/demo/live)', 'is_sensitive' => false, 'created_at' => $now, 'updated_at' => $now],
                ['setting_key' => 'forex_live_trading_enabled', 'setting_value' => 'false', 'description' => 'Live Forex execution lock', 'is_sensitive' => true, 'created_at' => $now, 'updated_at' => $now],
                ['setting_key' => 'global_live_trading_enabled', 'setting_value' => 'false', 'description' => 'Global real-money execution lock', 'is_sensitive' => true, 'created_at' => $now, 'updated_at' => $now],
                ['setting_key' => 'forex_paper_balance', 'setting_value' => '1000', 'description' => 'Initial Forex paper portfolio USD balance', 'is_sensitive' => false, 'created_at' => $now, 'updated_at' => $now],
                ['setting_key' => 'crypto_paper_balance', 'setting_value' => '1000', 'description' => 'Initial Crypto paper portfolio USD balance', 'is_sensitive' => false, 'created_at' => $now, 'updated_at' => $now],
            ]);
        }
    }

    public function down(): void
    {
        Schema::dropIfExists('paper_trading_accounts');
        Schema::dropIfExists('capital_allocations');
        Schema::dropIfExists('currency_exposures');
        Schema::dropIfExists('economic_events');
        Schema::dropIfExists('trading_instruments');
        Schema::dropIfExists('trading_brokers');
        Schema::dropIfExists('trading_markets');
    }
};
