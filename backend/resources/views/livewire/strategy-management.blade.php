<div class="space-y-6">
    <h1 class="text-xl font-semibold tracking-tight">Strategy Management</h1>

    <div class="p-5 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
        <table class="w-full text-sm text-left">
            <thead class="text-xs text-slate-400 border-b border-slate-200 dark:border-[#1a2747]">
                <tr>
                    <th class="py-2">Strategy</th>
                    <th class="py-2">Timeframe</th>
                    <th class="py-2">Allowed Regimes</th>
                    <th class="py-2">Status</th>
                    <th class="py-2 text-right">Action</th>
                </tr>
            </thead>
            <tbody class="divide-y divide-slate-200 dark:divide-[#1a2747]">
                @foreach ($strategies as $strategy)
                    <tr>
                        <td class="py-3 font-medium">{{ $strategy->name }}</td>
                        <td class="py-3 font-mono text-xs">{{ $strategy->timeframe }}</td>
                        <td class="py-3 text-xs text-slate-400">{{ $strategy->allowed_regimes }}</td>
                        <td class="py-3">
                            <span class="px-2 py-0.5 rounded text-xs {{ $strategy->is_enabled ? 'bg-emerald-500/20 text-emerald-400' : 'bg-slate-500/20 text-slate-400' }}">
                                {{ $strategy->is_enabled ? 'Enabled' : 'Disabled' }}
                            </span>
                        </td>
                        <td class="py-3 text-right">
                            <button wire:click="toggleStrategy({{ $strategy->id }})" class="px-3 py-1 rounded bg-blue-600 hover:bg-blue-500 text-white text-xs">
                                {{ $strategy->is_enabled ? 'Disable' : 'Enable' }}
                            </button>
                        </td>
                    </tr>
                @endforeach
            </tbody>
        </table>
    </div>
</div>
