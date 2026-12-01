<div class="space-y-6">
    <h1 class="text-xl font-semibold tracking-tight">Settings & Security</h1>

    @if ($statusMessage)
        <div class="p-3 rounded-lg bg-emerald-500/15 border border-emerald-500/30 text-emerald-400 text-sm">
            {{ $statusMessage }}
        </div>
    @endif

    <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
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
            <button type="submit" class="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium">
                Encrypt & Store Credentials
            </button>
        </form>

        <div class="p-5 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747] space-y-4">
            <h2 class="text-sm font-semibold">System Configuration</h2>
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
</div>
