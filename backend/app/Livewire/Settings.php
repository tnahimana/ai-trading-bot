<?php

namespace App\Livewire;

use App\Enums\UserRole;
use App\Services\CredentialVault;
use Illuminate\Support\Facades\DB;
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
    public string $statusMessage = '';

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
        $this->statusMessage = 'Encrypted credentials stored securely (AES-256-GCM).';
    }

    public function render()
    {
        $accounts = DB::table('exchange_accounts')->orderByDesc('created_at')->get();
        $auditLogs = DB::table('audit_logs')->orderByDesc('created_at')->limit(20)->get();
        $botSettings = DB::table('bot_settings')->orderBy('setting_key')->get();

        return view('livewire.settings', [
            'accounts' => $accounts,
            'auditLogs' => $auditLogs,
            'botSettings' => $botSettings,
        ]);
    }
}
