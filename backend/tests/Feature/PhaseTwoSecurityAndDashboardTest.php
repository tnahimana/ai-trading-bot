<?php

namespace Tests\Feature;

use App\Enums\UserRole;
use App\Livewire\BacktestingLab;
use App\Livewire\RiskManagementCenter;
use App\Livewire\Settings;
use App\Livewire\TradingTerminal;
use App\Models\User;
use App\Services\CredentialVault;
use App\Services\NotificationService;
use App\Services\TwoFactorService;
use Database\Seeders\NexusCoreSeeder;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Support\Facades\DB;
use Livewire\Livewire;
use RuntimeException;
use Tests\TestCase;

class PhaseTwoSecurityAndDashboardTest extends TestCase
{
    use RefreshDatabase;

    protected function setUp(): void
    {
        parent::setUp();
        $this->seed(NexusCoreSeeder::class);
    }

    public function test_unauthenticated_users_are_redirected_to_login(): void
    {
        $this->get('/')->assertRedirect('/login');
        $this->get('/settings')->assertRedirect('/login');
    }

    public function test_rbac_restricts_settings_to_admins_only(): void
    {
        $viewer = User::factory()->create(['role' => UserRole::VIEWER, 'is_active' => true]);
        $trader = User::factory()->create(['role' => UserRole::TRADER, 'is_active' => true]);
        $admin = User::factory()->create(['role' => UserRole::ADMIN, 'is_active' => true]);

        $this->actingAs($viewer)->get('/settings')->assertStatus(403);
        $this->actingAs($trader)->get('/settings')->assertStatus(403);
        $this->actingAs($admin)->get('/settings')->assertStatus(200);
    }

    public function test_all_seven_dashboard_pages_render_with_simulated_mode_banner(): void
    {
        $admin = User::factory()->create(['role' => UserRole::ADMIN, 'is_active' => true]);
        $this->actingAs($admin);

        foreach (['/', '/terminal', '/ai-center', '/strategies', '/backtesting', '/risk', '/settings'] as $route) {
            $response = $this->get($route);
            $response->assertStatus(200);
            $response->assertSee('PAPER MODE (SIMULATED');
        }
    }

    public function test_credential_vault_encrypts_decrypts_and_detects_tampering(): void
    {
        $vault = app(CredentialVault::class);
        $secret = 'binance-testnet-secret-1234567890abcdef';

        $encrypted = $vault->encrypt($secret);
        $this->assertNotSame($secret, $encrypted);
        $this->assertSame($secret, $vault->decrypt($encrypted));
        $this->assertSame('bina*******************************cdef', $vault->mask($secret));

        $tampered = substr($encrypted, 0, -4) . 'AAAA';
        $this->expectException(RuntimeException::class);
        $vault->decrypt($tampered);
    }

    public function test_two_factor_totp_generates_and_verifies_codes(): void
    {
        $twoFactor = app(TwoFactorService::class);
        $secret = $twoFactor->generateSecret();
        $code = $twoFactor->generateTotp($secret);

        $this->assertTrue($twoFactor->verifyCode($secret, $code));
        $this->assertFalse($twoFactor->verifyCode($secret, '000000'));
    }

    public function test_notification_service_prevents_duplicates(): void
    {
        $service = app(NotificationService::class);

        $first = $service->dispatch('order-fill-1001', 'in_app', 'order_filled', 'Order Filled', 'Bought 0.01 BTC');
        $second = $service->dispatch('order-fill-1001', 'in_app', 'order_filled', 'Order Filled', 'Bought 0.01 BTC');

        $this->assertTrue($first);
        $this->assertFalse($second);
        $this->assertSame(1, DB::table('notifications')->where('dedup_key', 'order-fill-1001')->count());
    }

    public function test_admin_can_store_encrypted_credentials_and_toggle_emergency_stop(): void
    {
        $admin = User::factory()->create(['role' => UserRole::ADMIN, 'is_active' => true]);

        Livewire::actingAs($admin)
            ->test(Settings::class)
            ->set('environment', 'testnet')
            ->set('label', 'CI Testnet Key')
            ->set('apiKey', 'test_api_key_1234567890')
            ->set('apiSecret', 'test_api_secret_1234567890')
            ->call('saveCredentials')
            ->assertHasNoErrors();

        $cred = DB::table('api_credentials')->first();
        $this->assertNotNull($cred);
        $this->assertStringNotContainsString('test_api_secret_1234567890', $cred->encrypted_api_secret);

        Livewire::actingAs($admin)
            ->test(RiskManagementCenter::class)
            ->call('toggleEmergencyStop');

        $risk = DB::table('risk_settings')->where('is_active', true)->first();
        $this->assertTrue((bool) $risk->emergency_stop_active);
        $this->assertSame(1, DB::table('risk_events')->where('event_type', 'emergency_stop')->count());
    }

    public function test_viewer_cannot_initiate_trade_and_emergency_stop_blocks_trade(): void
    {
        $viewer = User::factory()->create(['role' => UserRole::VIEWER, 'is_active' => true]);
        Livewire::actingAs($viewer)
            ->test(TradingTerminal::class)
            ->call('initiateTrade')
            ->assertForbidden();

        $admin = User::factory()->create(['role' => UserRole::ADMIN, 'is_active' => true]);
        DB::table('risk_settings')->where('is_active', true)->update(['emergency_stop_active' => true]);

        Livewire::actingAs($admin)
            ->test(TradingTerminal::class)
            ->call('initiateTrade')
            ->assertSet('tradeError', true);
    }

    public function test_admin_can_manually_terminate_open_paper_position_and_viewer_cannot(): void
    {
        $admin = User::factory()->create(['role' => UserRole::ADMIN, 'is_active' => true]);
        $viewer = User::factory()->create(['role' => UserRole::VIEWER, 'is_active' => true]);

        $accId = DB::table('exchange_accounts')->insertGetId([
            'user_id' => $admin->id,
            'exchange' => 'binance',
            'environment' => 'testnet',
            'label' => 'Test Paper Account',
            'is_active' => true,
            'spot_enabled' => true,
            'withdrawals_disabled_verified' => true,
            'created_at' => now(),
            'updated_at' => now(),
        ]);

        $pairId = DB::table('trading_pairs')->where('symbol', 'BTC/USDT')->value('id');
        $posId = DB::table('positions')->insertGetId([
            'exchange_account_id' => $accId,
            'trading_pair_id' => $pairId,
            'trading_mode' => 'paper',
            'status' => 'open',
            'quantity' => '0.01000000',
            'entry_price' => '50000.00000000',
            'current_price' => '51000.00000000',
            'stop_loss_price' => '49000.00000000',
            'take_profit_price' => '53000.00000000',
            'opened_at' => now(),
            'created_at' => now(),
            'updated_at' => now(),
        ]);

        Livewire::actingAs($viewer)
            ->test(TradingTerminal::class)
            ->call('terminatePosition', $posId)
            ->assertForbidden();

        Livewire::actingAs($admin)
            ->test(TradingTerminal::class)
            ->call('terminatePosition', $posId)
            ->assertSet('tradeError', false);

        $this->assertSame('closed', DB::table('positions')->where('id', $posId)->value('status'));
        $this->assertSame('manual_terminate', DB::table('trades')->where('position_id', $posId)->value('exit_reason'));
    }

    public function test_viewer_cannot_create_short_term_trade_from_backtest_and_emergency_stop_blocks_it(): void
    {
        $viewer = User::factory()->create(['role' => UserRole::VIEWER, 'is_active' => true]);
        Livewire::actingAs($viewer)
            ->test(BacktestingLab::class)
            ->call('createShortTermTrade', 1)
            ->assertForbidden();

        $admin = User::factory()->create(['role' => UserRole::ADMIN, 'is_active' => true]);
        DB::table('risk_settings')->where('is_active', true)->update(['emergency_stop_active' => true]);

        Livewire::actingAs($admin)
            ->test(BacktestingLab::class)
            ->call('createShortTermTrade', 1)
            ->assertSet('statusError', true);
    }
}
