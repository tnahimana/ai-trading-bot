<?php

namespace Tests\Feature;

use App\Enums\UserRole;
use App\Livewire\ForexTerminal;
use App\Models\User;
use Database\Seeders\NexusCoreSeeder;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;
use Livewire\Livewire;
use Tests\TestCase;

class MultiMarketForexTest extends TestCase
{
    use RefreshDatabase;

    public function test_multi_market_forex_tables_and_safe_defaults_exist(): void
    {
        $this->seed(NexusCoreSeeder::class);

        foreach ([
            'trading_markets',
            'trading_brokers',
            'trading_instruments',
            'economic_events',
            'currency_exposures',
            'capital_allocations',
            'paper_trading_accounts',
        ] as $table) {
            $this->assertTrue(Schema::hasTable($table), "Missing table: {$table}");
        }

        $this->assertSame(7, DB::table('trading_instruments')->where('market_code', 'forex')->count());
        $this->assertSame('1000.00', number_format((float) DB::table('paper_trading_accounts')->where('market_code', 'forex')->value('initial_balance_usd'), 2, '.', ''));
        $this->assertSame('1000.00', number_format((float) DB::table('paper_trading_accounts')->where('market_code', 'crypto')->value('initial_balance_usd'), 2, '.', ''));
        $this->assertSame('false', DB::table('bot_settings')->where('setting_key', 'global_live_trading_enabled')->value('setting_value'));
        $this->assertSame('false', DB::table('bot_settings')->where('setting_key', 'forex_live_trading_enabled')->value('setting_value'));
    }

    public function test_forex_and_economic_calendar_routes_require_auth_and_render(): void
    {
        $this->seed(NexusCoreSeeder::class);

        $this->get('/forex')->assertRedirect('/login');
        $this->get('/economic-calendar')->assertRedirect('/login');

        $trader = User::factory()->create(['role' => UserRole::TRADER]);
        $this->actingAs($trader)->get('/forex')->assertStatus(200)->assertSee('Forex Trading Terminal');
        $this->actingAs($trader)->get('/economic-calendar')->assertStatus(200)->assertSee('Macroeconomic Calendar');
    }

    public function test_forex_terminal_toggle_is_role_protected_and_audited(): void
    {
        $this->seed(NexusCoreSeeder::class);

        $viewer = User::factory()->create(['role' => UserRole::VIEWER]);
        $this->actingAs($viewer);
        Livewire::test(ForexTerminal::class)
            ->call('toggleForexTrading')
            ->assertForbidden();

        $trader = User::factory()->create(['role' => UserRole::TRADER]);
        $this->actingAs($trader);
        Livewire::test(ForexTerminal::class)
            ->call('toggleForexTrading')
            ->assertSet('statusMessage', 'Forex paper trading paused (open positions remain monitored).');

        $this->assertSame('false', DB::table('bot_settings')->where('setting_key', 'forex_trading_enabled')->value('setting_value'));
        $this->assertDatabaseHas('audit_logs', [
            'user_id' => $trader->id,
            'action' => 'forex_trading.toggled',
        ]);
    }
}
