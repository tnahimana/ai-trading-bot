<?php

namespace Database\Seeders;

use Illuminate\Database\Seeder;
use Illuminate\Support\Facades\DB;

class NexusCoreSeeder extends Seeder
{
    public function run(): void
    {
        $now = now();

        $pairs = [
            ['symbol' => 'BTC/USDT', 'exchange_symbol' => 'BTCUSDT', 'base_asset' => 'BTC', 'quote_asset' => 'USDT', 'min_qty' => '0.0000100000', 'step_size' => '0.0000100000', 'tick_size' => '0.0100000000', 'min_notional' => '10.0000000000'],
            ['symbol' => 'ETH/USDT', 'exchange_symbol' => 'ETHUSDT', 'base_asset' => 'ETH', 'quote_asset' => 'USDT', 'min_qty' => '0.0001000000', 'step_size' => '0.0001000000', 'tick_size' => '0.0100000000', 'min_notional' => '10.0000000000'],
            ['symbol' => 'BNB/USDT', 'exchange_symbol' => 'BNBUSDT', 'base_asset' => 'BNB', 'quote_asset' => 'USDT', 'min_qty' => '0.0010000000', 'step_size' => '0.0010000000', 'tick_size' => '0.0100000000', 'min_notional' => '10.0000000000'],
            ['symbol' => 'SOL/USDT', 'exchange_symbol' => 'SOLUSDT', 'base_asset' => 'SOL', 'quote_asset' => 'USDT', 'min_qty' => '0.0100000000', 'step_size' => '0.0100000000', 'tick_size' => '0.0100000000', 'min_notional' => '10.0000000000'],
            ['symbol' => 'XRP/USDT', 'exchange_symbol' => 'XRPUSDT', 'base_asset' => 'XRP', 'quote_asset' => 'USDT', 'min_qty' => '1.0000000000', 'step_size' => '1.0000000000', 'tick_size' => '0.0001000000', 'min_notional' => '10.0000000000'],
        ];

        foreach ($pairs as $pair) {
            DB::table('trading_pairs')->updateOrInsert(
                ['symbol' => $pair['symbol']],
                array_merge($pair, [
                    'max_qty' => '9000000.0000000000',
                    'maker_fee_rate' => '0.001000',
                    'taker_fee_rate' => '0.001000',
                    'is_active' => true,
                    'created_at' => $now,
                    'updated_at' => $now,
                ])
            );
        }

        DB::table('risk_settings')->updateOrInsert(
            ['profile_name' => 'default_conservative'],
            [
                'risk_per_trade_pct' => '0.5000',
                'max_risk_per_trade_pct' => '1.0000',
                'max_daily_loss_pct' => '2.0000',
                'max_weekly_loss_pct' => '5.0000',
                'max_portfolio_drawdown_pct' => '10.0000',
                'max_simultaneous_positions' => 3,
                'max_asset_allocation_pct' => '20.0000',
                'min_reward_to_risk_ratio' => '2.0000',
                'consecutive_loss_limit' => 3,
                'cooldown_minutes' => 240,
                'stale_data_max_seconds' => 15,
                'emergency_stop_active' => false,
                'is_active' => true,
                'created_at' => $now,
                'updated_at' => $now,
            ]
        );

        $strategies = [
            ['code' => 'trend_following', 'name' => 'AI-Assisted Trend Following', 'timeframe' => '1h', 'allowed_regimes' => json_encode(['strong_bull', 'weak_bull'])],
            ['code' => 'mean_reversion', 'name' => 'Mean Reversion', 'timeframe' => '15m', 'allowed_regimes' => json_encode(['sideways'])],
            ['code' => 'breakout', 'name' => 'Breakout Trading', 'timeframe' => '1h', 'allowed_regimes' => json_encode(['sideways', 'weak_bull'])],
            ['code' => 'ai_swing', 'name' => 'AI Multi-Timeframe Swing', 'timeframe' => '4h', 'allowed_regimes' => json_encode(['strong_bull', 'weak_bull'])],
            ['code' => 'adaptive', 'name' => 'Adaptive Strategy Selector', 'timeframe' => '1h', 'allowed_regimes' => json_encode(['strong_bull', 'weak_bull', 'sideways'])],
        ];

        foreach ($strategies as $strategy) {
            DB::table('strategies')->updateOrInsert(
                ['code' => $strategy['code']],
                array_merge($strategy, [
                    'is_enabled' => true,
                    'is_live_authorized' => false,
                    'created_at' => $now,
                    'updated_at' => $now,
                ])
            );
        }

        $settings = [
            ['setting_key' => 'trading_mode', 'setting_value' => 'paper', 'description' => 'Active trading mode (backtesting|paper|testnet|live)'],
            ['setting_key' => 'live_trading_enabled', 'setting_value' => 'false', 'description' => 'Master live trading gate (locked by default)'],
            ['setting_key' => 'futures_enabled', 'setting_value' => 'false', 'description' => 'Futures/Margin/Leverage strictly disabled'],
            ['setting_key' => 'withdrawals_enabled', 'setting_value' => 'false', 'description' => 'Withdrawals strictly disabled'],
        ];

        foreach ($settings as $setting) {
            DB::table('bot_settings')->updateOrInsert(
                ['setting_key' => $setting['setting_key']],
                array_merge($setting, ['is_sensitive' => false, 'created_at' => $now, 'updated_at' => $now])
            );
        }
    }
}
