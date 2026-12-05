<div class="space-y-6">
    <h1 class="text-xl font-semibold tracking-tight">Settings &amp; Security</h1>

    @if ($statusMessage)
        <div class="p-3 rounded-lg text-sm {{ $statusError ? 'bg-rose-500/15 border border-rose-500/30 text-rose-400' : 'bg-emerald-500/15 border border-emerald-500/30 text-emerald-400' }}">
            {{ $statusMessage }}
        </div>
    @endif

    @if ($errors->any())
        <div class="p-3 rounded-lg bg-rose-500/15 border border-rose-500/30 text-rose-400 text-xs space-y-1">
            @foreach ($errors->all() as $error)
                <div>{{ $error }}</div>
            @endforeach
        </div>
    @endif

    <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <!-- Add Credentials -->
        <form wire:submit="saveCredentials" class="p-5 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747] space-y-4">
            <h2 class="text-sm font-semibold">Add Encrypted Binance Spot Credentials</h2>
            <div>
                <label class="block text-xs text-slate-400 mb-1">Environment</label>
                <select wire:model="environment" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-3 py-2 text-sm">
                    <option value="testnet">Binance Spot Testnet (Recommended)</option>
                    <option value="live">Binance Spot Production (Locked until approved)</option>
                </select>
            </div>
            <div>
                <label class="block text-xs text-slate-400 mb-1">Label</label>
                <input type="text" wire:model="label" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-3 py-2 text-sm">
            </div>
            <div>
                <label class="block text-xs text-slate-400 mb-1">API Key</label>
                <input type="password" wire:model="apiKey" autocomplete="off" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-3 py-2 text-sm">
            </div>
            <div>
                <label class="block text-xs text-slate-400 mb-1">API Secret</label>
                <input type="password" wire:model="apiSecret" autocomplete="off" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-3 py-2 text-sm">
            </div>
            <button type="submit" wire:loading.attr="disabled" wire:target="saveCredentials"
                    class="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-60 text-white text-sm font-medium">
                <span wire:loading.remove wire:target="saveCredentials">Encrypt &amp; Store Credentials</span>
                <span wire:loading wire:target="saveCredentials">Encrypting...</span>
            </button>
        </form>

        <!-- System Configuration & Mode -->
        <div class="p-5 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747] space-y-4" wire:poll.10s>
            <div class="flex flex-wrap items-center justify-between gap-2">
                <h2 class="text-sm font-semibold">System Configuration</h2>
                <div class="flex items-center gap-1.5 text-xs">
                    <button wire:click="setTradingMode('paper')"
                            class="px-2.5 py-1 rounded-lg font-medium transition {{ $tradingMode === 'paper' ? 'bg-amber-500/20 text-amber-400 border border-amber-500/40' : 'bg-slate-100 dark:bg-[#111b33] text-slate-400 border border-slate-300 dark:border-[#1a2747]' }}">
                        Paper
                    </button>
                    <button wire:click="setTradingMode('testnet')"
                            class="px-2.5 py-1 rounded-lg font-medium transition {{ $tradingMode === 'testnet' ? 'bg-blue-500/20 text-blue-400 border border-blue-500/40' : 'bg-slate-100 dark:bg-[#111b33] text-slate-400 border border-slate-300 dark:border-[#1a2747]' }}">
                        Testnet
                    </button>
                    <span class="px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-[#111b33] text-slate-500 border border-slate-200 dark:border-[#1a2747] cursor-not-allowed" title="Live trading is locked by server environment policy">
                        Live (Locked)
                    </span>
                </div>
            </div>
            <div class="space-y-2 text-xs">
                @foreach ($botSettings as $setting)
                    <div class="flex justify-between p-2 rounded bg-slate-100 dark:bg-[#111b33]">
                        <span class="font-mono">{{ $setting->setting_key }}</span>
                        <span class="font-semibold text-blue-400">{{ $setting->setting_value }}</span>
                    </div>
                @endforeach
            </div>
        </div>
    </div>

    <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <!-- Stored Exchange Accounts -->
        <div class="p-5 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747] space-y-4" wire:poll.10s>
            <h2 class="text-sm font-semibold">Stored Exchange Accounts</h2>
            @if ($accounts->isEmpty())
                <p class="text-xs text-slate-400">No exchange accounts configured yet.</p>
            @else
                <div class="space-y-2 text-xs">
                    @foreach ($accounts as $acc)
                        @php $revoked = (bool) ($acc->is_revoked ?? false) || ! (bool) $acc->is_active; @endphp
                        <div class="flex items-center justify-between gap-3 p-3 rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-200 dark:border-[#1a2747]">
                            <div class="min-w-0">
                                <div class="font-semibold text-slate-900 dark:text-slate-100 truncate">{{ $acc->label }}</div>
                                <div class="font-mono text-[11px] text-slate-400 mt-0.5">
                                    {{ strtoupper($acc->environment) }}
                                    @if ($acc->key_fingerprint)
                                        • {{ substr($acc->key_fingerprint, 0, 12) }}…
                                    @endif
                                </div>
                            </div>
                            <div class="flex items-center gap-2 shrink-0">
                                <span class="px-2 py-0.5 rounded text-[11px] font-medium {{ $revoked ? 'bg-rose-500/15 text-rose-400' : 'bg-emerald-500/15 text-emerald-400' }}">
                                    {{ $revoked ? 'Revoked' : 'Active' }}
                                </span>
                                @if (! $revoked)
                                    <button wire:click="revokeAccount({{ $acc->id }})"
                                            wire:confirm="Deactivate '{{ $acc->label }}' and revoke its API credentials?"
                                            class="px-2.5 py-1 rounded bg-rose-600/15 hover:bg-rose-600/25 text-rose-400 border border-rose-500/30 text-[11px] font-medium">
                                        Revoke
                                    </button>
                                @endif
                            </div>
                        </div>
                    @endforeach
                </div>
            @endif
        </div>

        <!-- Change Password -->
        <form wire:submit="updatePassword" class="p-5 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747] space-y-4">
            <h2 class="text-sm font-semibold">Update Account Password</h2>
            <div>
                <label class="block text-xs text-slate-400 mb-1">Current Password</label>
                <input type="password" wire:model="currentPassword" autocomplete="current-password" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-3 py-2 text-sm">
            </div>
            <div>
                <label class="block text-xs text-slate-400 mb-1">New Password (min 10 chars)</label>
                <input type="password" wire:model="newPassword" autocomplete="new-password" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-3 py-2 text-sm">
            </div>
            <div>
                <label class="block text-xs text-slate-400 mb-1">Confirm New Password</label>
                <input type="password" wire:model="newPasswordConfirmation" autocomplete="new-password" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-3 py-2 text-sm">
            </div>
            <button type="submit" wire:loading.attr="disabled" wire:target="updatePassword"
                    class="px-4 py-2 rounded-lg bg-slate-700 hover:bg-slate-600 text-white text-sm font-medium">
                Update Password
            </button>
        </form>
    </div>

    <!-- Exness MT5 Demo / MetaApi Bridge -->
    <div class="p-5 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747] space-y-4">
        <div class="flex items-center justify-between">
            <div>
                <h2 class="text-sm font-semibold">Forex Broker — Exness MT5 Demo (MetaApi Bridge)</h2>
                <p class="text-xs text-slate-400">Encrypted MetaApi token storage for routing Demo MT5 orders (Live remains locked off)</p>
            </div>
            <span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">DEMO ONLY</span>
        </div>

        <form wire:submit="saveForexBrokerSettings" class="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
                <label class="block text-xs text-slate-400 mb-1">Exness MT5 Server</label>
                <input type="text" wire:model="exnessServer" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-3 py-2 text-sm font-mono">
            </div>
            <div>
                <label class="block text-xs text-slate-400 mb-1">Exness MT5 Login</label>
                <input type="text" wire:model="exnessLogin" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-3 py-2 text-sm font-mono">
            </div>
            <div>
                <label class="block text-xs text-slate-400 mb-1">MetaApi Account ID</label>
                <input type="text" wire:model="metaapiAccountId" placeholder="MetaApi Account UUID" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-3 py-2 text-sm font-mono">
            </div>
            <div>
                <label class="block text-xs text-slate-400 mb-1">MetaApi API Token (encrypted at rest)</label>
                <input type="password" wire:model="metaapiToken" placeholder="Paste MetaApi auth-token" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-3 py-2 text-sm font-mono">
            </div>
            <div class="md:col-span-2">
                <button type="submit" wire:loading.attr="disabled" wire:target="saveForexBrokerSettings"
                        class="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium">
                    Save Exness MT5 Demo Bridge
                </button>
            </div>
        </form>
    </div>

    <!-- Security Audit Log -->
    <div class="p-5 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]" wire:poll.10s>
        <h2 class="text-sm font-semibold mb-3">Recent Security Audit Log</h2>
        @if ($auditLogs->isEmpty())
            <p class="text-xs text-slate-400">No audit events recorded yet.</p>
        @else
            <div class="overflow-x-auto">
                <table class="w-full text-xs text-left min-w-[640px]">
                    <thead class="text-[11px] uppercase tracking-wider text-slate-400 border-b border-slate-200 dark:border-[#1a2747]">
                        <tr>
                            <th class="py-2 pr-3">Action</th>
                            <th class="py-2 pr-3">User</th>
                            <th class="py-2 pr-3">Target</th>
                            <th class="py-2 pr-3">IP</th>
                            <th class="py-2 text-right">Timestamp</th>
                        </tr>
                    </thead>
                    <tbody class="divide-y divide-slate-200 dark:divide-[#1a2747] font-mono">
                        @foreach ($auditLogs as $log)
                            <tr>
                                <td class="py-2 pr-3 text-blue-400 font-semibold">{{ $log->action }}</td>
                                <td class="py-2 pr-3 font-sans text-slate-700 dark:text-slate-300">{{ $log->user_name ?? 'System' }}</td>
                                <td class="py-2 pr-3 text-slate-400">{{ $log->target_type }}{{ $log->target_id ? '#' . $log->target_id : '' }}</td>
                                <td class="py-2 pr-3 text-slate-400">{{ $log->ip_address ?? '-' }}</td>
                                <td class="py-2 text-right text-slate-400">{{ $log->created_at }}</td>
                            </tr>
                        @endforeach
                    </tbody>
                </table>
            </div>
        @endif
    </div>
</div>
