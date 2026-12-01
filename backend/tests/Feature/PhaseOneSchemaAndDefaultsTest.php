<?php

namespace Tests\Feature;

use App\Enums\TradingMode;
use Database\Seeders\NexusCoreSeeder;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;
use Tests\TestCase;

class PhaseOneSchemaAndDefaultsTest extends TestCase
{
    use RefreshDatabase;

    public function test_all_core_trading_tables_exist(): void
    {
        $expectedTables = [
            'users', 'exchange_accounts', 'api_credentials',
            'trading_pairs', 'market_candles', 'market_snapshots',
            'strategies', 'strategy_parameters', 'market_regimes',
            'ai_models', 'model_versions', 'model_training_runs', 'model_predictions',
            'trading_signals', 'trade_orders', 'order_fills', 'positions', 'trades',
            'portfolio_snapshots', 'performance_metrics', 'risk_settings', 'risk_events',
            'backtest_runs', 'backtest_results', 'sentiment_records',
            'notifications', 'system_logs', 'audit_logs', 'bot_settings',
        ];

        foreach ($expectedTables as $table) {
            $this->assertTrue(Schema::hasTable($table), "Missing expected table: {$table}");
        }
    }

    public function test_core_seeder_populates_safe_defaults_and_disables_live_trading(): void
    {
        $this->seed(NexusCoreSeeder::class);

        $this->assertSame(5, DB::table('trading_pairs')->count());
        $this->assertSame(5, DB::table('strategies')->count());

        $mode = DB::table('bot_settings')->where('setting_key', 'trading_mode')->value('setting_value');
        $liveEnabled = DB::table('bot_settings')->where('setting_key', 'live_trading_enabled')->value('setting_value');

        $this->assertSame(TradingMode::PAPER->value, $mode);
        $this->assertSame('false', $liveEnabled);

        $risk = DB::table('risk_settings')->where('profile_name', 'default_conservative')->first();
        $this->assertNotNull($risk);
        $this->assertEquals(3, $risk->max_simultaneous_positions);
        $this->assertEquals(0.5, (float) $risk->risk_per_trade_pct);
        $this->assertEquals(10.0, (float) $risk->max_portfolio_drawdown_pct);
    }
}
