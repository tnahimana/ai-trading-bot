<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        $now = now();
        if (Schema::hasTable('trading_brokers')) {
            DB::table('trading_brokers')->insertOrIgnore([
                'code' => 'exness_mt5_demo',
                'name' => 'Exness MT5 Demo (Remote Worker)',
                'market_code' => 'forex',
                'environment' => 'demo',
                'is_active' => true,
                'live_authorized' => false,
                'capabilities' => json_encode(['shorting' => true, 'sl_tp' => true, 'requires_windows_mt5_worker' => true]),
                'created_at' => $now,
                'updated_at' => $now,
            ]);
        }
    }

    public function down(): void
    {
        if (Schema::hasTable('trading_brokers')) {
            DB::table('trading_brokers')->where('code', 'exness_mt5_demo')->delete();
        }
    }
};
