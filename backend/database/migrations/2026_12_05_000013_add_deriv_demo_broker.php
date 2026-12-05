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
                'code' => 'deriv_demo',
                'name' => 'Deriv WebSocket v3 Demo',
                'market_code' => 'forex',
                'environment' => 'demo',
                'is_active' => true,
                'live_authorized' => false,
                'capabilities' => json_encode(['shorting' => true, 'sl_tp' => true, 'websocket' => true]),
                'created_at' => $now,
                'updated_at' => $now,
            ]);
        }
    }

    public function down(): void
    {
        if (Schema::hasTable('trading_brokers')) {
            DB::table('trading_brokers')->where('code', 'deriv_demo')->delete();
        }
    }
};
