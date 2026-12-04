<?php

namespace App\Livewire;

use App\Enums\UserRole;
use App\Services\CredentialVault;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Hash;
use Livewire\Attributes\Layout;
use Livewire\Attributes\Title;
use Livewire\Component;

#[Layout('components.layouts.app')]
#[Title('Settings & Security')]
class Settings extends Component
{
    public string $environment = 'testnet';
    public string $label = 'Binance Spot Testnet';
    public string $apiKey = '';
    public string $apiSecret = '';
    public string $currentPassword = '';
    public string $newPassword = '';
    public string $newPasswordConfirmation = '';
    public string $statusMessage = '';
    public bool $statusError = false;

    public function saveCredentials(CredentialVault $vault): void
    {
        $user = auth()->user();
        if (! $user || ! $user->hasRole(UserRole::ADMIN)) {
            abort(403, 'Only administrators can configure exchange credentials.');
        }

        $this->validate([
            'environment' => 'required|in:testnet,live',
            'label' => 'required|string|max:100',
            'apiKey' => 'required|string|min:16',
            'apiSecret' => 'required|string|min:16',
        ]);

        $now = now();
        $accountId = DB::table('exchange_accounts')->insertGetId([
            'user_id' => $user->id,
            'exchange' => 'binance',
            'environment' => $this->environment,
            'label' => $this->label,
            'is_active' => true,
            'spot_enabled' => true,
            'withdrawals_disabled_verified' => false,
            'created_at' => $now,
            'updated_at' => $now,
        ]);

        DB::table('api_credentials')->insert([
            'exchange_account_id' => $accountId,
            'encrypted_api_key' => $vault->encrypt($this->apiKey),
            'encrypted_api_secret' => $vault->encrypt($this->apiSecret),
            'key_fingerprint' => $vault->fingerprint($this->apiKey),
            'encryption_version' => 'aes-256-gcm',
            'is_revoked' => false,
            'created_at' => $now,
            'updated_at' => $now,
        ]);

        DB::table('audit_logs')->insert([
            'user_id' => $user->id,
            'action' => 'credentials.stored',
            'target_type' => 'exchange_accounts',
            'target_id' => $accountId,
            'ip_address' => request()->ip(),
            'new_values' => json_encode(['environment' => $this->environment, 'masked_key' => $vault->mask($this->apiKey)]),
            'created_at' => $now,
        ]);

        $this->apiKey = '';
        $this->apiSecret = '';
        $this->statusError = false;
        $this->statusMessage = 'Encrypted credentials stored securely (AES-256-GCM).';
    }

    public function revokeAccount(int $accountId): void
    {
        $user = auth()->user();
        if (! $user || ! $user->hasRole(UserRole::ADMIN)) {
            abort(403, 'Only administrators can revoke exchange credentials.');
        }

        $account = DB::table('exchange_accounts')->where('id', $accountId)->first();
        if (! $account) {
            return;
        }

        $now = now();
        DB::table('exchange_accounts')->where('id', $accountId)->update([
            'is_active' => false,
            'updated_at' => $now,
        ]);
        DB::table('api_credentials')->where('exchange_account_id', $accountId)->update([
            'is_revoked' => true,
            'updated_at' => $now,
        ]);

        DB::table('audit_logs')->insert([
            'user_id' => $user->id,
            'action' => 'credentials.revoked',
            'target_type' => 'exchange_accounts',
            'target_id' => $accountId,
            'ip_address' => request()->ip(),
            'old_values' => json_encode(['is_active' => (bool) $account->is_active]),
            'new_values' => json_encode(['is_active' => false, 'is_revoked' => true]),
            'created_at' => $now,
        ]);

        $this->statusError = false;
        $this->statusMessage = "Account '{$account->label}' deactivated and API credentials revoked.";
    }

    public function setTradingMode(string $mode): void
    {
        $user = auth()->user();
        if (! $user || ! $user->hasRole(UserRole::ADMIN)) {
            abort(403, 'Only administrators can change trading mode.');
        }

        if (! in_array($mode, ['paper', 'testnet'], true)) {
            $this->statusError = true;
            $this->statusMessage = 'Live trading mode is locked by system policy. Only paper or testnet allowed.';
            return;
        }

        $oldMode = DB::table('bot_settings')->where('setting_key', 'trading_mode')->value('setting_value') ?? 'paper';
        $now = now();

        DB::table('bot_settings')->updateOrInsert(
            ['setting_key' => 'trading_mode'],
            ['setting_value' => $mode, 'updated_at' => $now]
        );

        DB::table('audit_logs')->insert([
            'user_id' => $user->id,
            'action' => 'bot.trading_mode_changed',
            'target_type' => 'bot_settings',
            'ip_address' => request()->ip(),
            'old_values' => json_encode(['trading_mode' => $oldMode]),
            'new_values' => json_encode(['trading_mode' => $mode]),
            'created_at' => $now,
        ]);

        $this->statusError = false;
        $this->statusMessage = 'Trading mode switched to ' . strtoupper($mode) . '.';
    }

    public function updatePassword(): void
    {
        $user = auth()->user();
        if (! $user) {
            abort(403);
        }

        $this->validate([
            'currentPassword' => 'required|string',
            'newPassword' => 'required|string|min:10|same:newPasswordConfirmation',
        ]);

        if (! Hash::check($this->currentPassword, $user->password)) {
            $this->statusError = true;
            $this->statusMessage = 'Current password is incorrect.';
            return;
        }

        $now = now();
        DB::table('users')->where('id', $user->id)->update([
            'password' => Hash::make($this->newPassword),
            'updated_at' => $now,
        ]);

        DB::table('audit_logs')->insert([
            'user_id' => $user->id,
            'action' => 'user.password_changed',
            'target_type' => 'users',
            'target_id' => $user->id,
            'ip_address' => request()->ip(),
            'created_at' => $now,
        ]);

        $this->currentPassword = '';
        $this->newPassword = '';
        $this->newPasswordConfirmation = '';
        $this->statusError = false;
        $this->statusMessage = 'Password updated successfully.';
    }

    public function render()
    {
        $accounts = DB::table('exchange_accounts')
            ->leftJoin('api_credentials', 'exchange_accounts.id', '=', 'api_credentials.exchange_account_id')
            ->orderByDesc('exchange_accounts.created_at')
            ->select(
                'exchange_accounts.*',
                'api_credentials.key_fingerprint',
                'api_credentials.is_revoked'
            )
            ->get();

        $auditLogs = DB::table('audit_logs')
            ->leftJoin('users', 'audit_logs.user_id', '=', 'users.id')
            ->orderByDesc('audit_logs.created_at')
            ->limit(20)
            ->select('audit_logs.*', 'users.name as user_name')
            ->get();

        $botSettings = DB::table('bot_settings')->orderBy('setting_key')->get();
        $tradingMode = $botSettings->firstWhere('setting_key', 'trading_mode')->setting_value ?? 'paper';

        return view('livewire.settings', [
            'accounts' => $accounts,
            'auditLogs' => $auditLogs,
            'botSettings' => $botSettings,
            'tradingMode' => $tradingMode,
        ]);
    }
}
