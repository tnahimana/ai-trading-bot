<div class="space-y-6" wire:poll.10s>
    <div class="flex flex-wrap items-center justify-between gap-4">
        <div>
            <h1 class="text-xl font-semibold tracking-tight">Strategy Management</h1>
            <p class="text-xs text-slate-400 mt-0.5">Enable or disable autonomous &amp; manual strategies and active trading pairs.</p>
        </div>
        <div class="text-xs text-slate-400 font-mono">
            {{ $strategies->where('is_enabled', true)->count() }}/{{ $strategies->count() }} Strategies Active
            <span class="mx-1.5 text-slate-600">•</span>
            {{ $pairs->where('is_active', true)->count() }}/{{ $pairs->count() }} Pairs Active
        </div>
    </div>

    <!-- Strategies Table -->
    <div class="p-5 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747] overflow-x-auto">
        <table class="w-full text-sm text-left min-w-[720px]">
            <thead class="text-xs text-slate-400 border-b border-slate-200 dark:border-[#1a2747]">
                <tr>
                    <th class="py-2 pr-4">Strategy</th>
                    <th class="py-2 pr-4">TF</th>
                    <th class="py-2 pr-4">Allowed Regimes</th>
                    <th class="py-2 pr-4">Trades / Win Rate</th>
                    <th class="py-2 pr-4">Net PnL</th>
                    <th class="py-2 pr-4">Status</th>
                    <th class="py-2 text-right">Action</th>
                </tr>
            </thead>
            <tbody class="divide-y divide-slate-200 dark:divide-[#1a2747]">
                @foreach ($strategies as $strategy)
                    @php
                        $regimes = json_decode($strategy->allowed_regimes ?? '[]', true);
                        if (! is_array($regimes)) {
                            $regimes = [];
                        }
                        $stat = $strategyStats->get($strategy->id);
                        $totalTrades = $stat ? (int) $stat->total_trades : 0;
                        $wins = $stat ? (int) $stat->wins : 0;
                        $winRate = $totalTrades > 0 ? round(($wins / $totalTrades) * 100, 1) : 0.0;
                        $netPnl = $stat ? (float) $stat->net_pnl : 0.0;
                    @endphp
                    <tr>
                        <td class="py-3 pr-4">
                            <div class="font-medium">{{ $strategy->name }}</div>
                            @if (! empty($strategy->description))
                                <div class="text-[11px] text-slate-400 mt-0.5 max-w-xs">{{ $strategy->description }}</div>
                            @endif
                        </td>
                        <td class="py-3 pr-4 font-mono text-xs">
                            <span class="px-2 py-0.5 rounded bg-slate-100 dark:bg-[#111b33] border border-slate-200 dark:border-[#1a2747]">
                                {{ $strategy->timeframe }}
                            </span>
                        </td>
                        <td class="py-3 pr-4">
                            <div class="flex flex-wrap gap-1">
                                @forelse ($regimes as $regime)
                                    <span class="px-2 py-0.5 rounded text-[11px] bg-blue-500/10 border border-blue-500/20 text-blue-400">
                                        {{ ucwords(str_replace('_', ' ', $regime)) }}
                                    </span>
                                @empty
                                    <span class="text-xs text-slate-400">All</span>
                                @endforelse
                            </div>
                        </td>
                        <td class="py-3 pr-4 font-mono text-xs tabular-nums">
                            @if ($totalTrades > 0)
                                <span>{{ $totalTrades }}</span>
                                <span class="text-slate-400 ml-1">({{ $winRate }}%)</span>
                            @else
                                <span class="text-slate-500">0</span>
                            @endif
                        </td>
                        <td class="py-3 pr-4 font-mono text-xs tabular-nums {{ $netPnl > 0 ? 'text-emerald-400' : ($netPnl < 0 ? 'text-rose-400' : 'text-slate-400') }}">
                            {{ $netPnl >= 0 ? '+' : '' }}${{ number_format($netPnl, 2) }}
                        </td>
                        <td class="py-3 pr-4">
                            <span class="px-2 py-0.5 rounded text-xs font-medium {{ $strategy->is_enabled ? 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/30' : 'bg-slate-500/15 text-slate-400 border border-slate-500/30' }}">
                                {{ $strategy->is_enabled ? 'Enabled' : 'Disabled' }}
                            </span>
                        </td>
                        <td class="py-3 text-right">
                            <button wire:click="toggleStrategy({{ $strategy->id }})"
                                    wire:loading.attr="disabled"
                                    class="px-3 py-1 rounded-lg text-xs font-medium transition {{ $strategy->is_enabled ? 'bg-rose-600/15 hover:bg-rose-600/25 text-rose-400 border border-rose-500/30' : 'bg-blue-600 hover:bg-blue-500 text-white' }}">
                                {{ $strategy->is_enabled ? 'Disable' : 'Enable' }}
                            </button>
                        </td>
                    </tr>
                @endforeach
            </tbody>
        </table>
    </div>

    <!-- Active Trading Pairs -->
    <div class="p-5 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747] space-y-4">
        <div>
            <h2 class="text-sm font-semibold">Trading Pairs</h2>
            <p class="text-xs text-slate-400 mt-0.5">Pairs scanned by the autonomous backtesting worker and available in the Live Terminal.</p>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            @foreach ($pairs as $pair)
                <div class="p-3.5 rounded-xl bg-slate-50 dark:bg-[#111b33] border border-slate-200 dark:border-[#1a2747] flex items-center justify-between gap-3">
                    <div>
                        <div class="font-semibold text-sm">{{ $pair->symbol }}</div>
                        <div class="text-[11px] font-mono text-slate-400">{{ $pair->exchange_symbol }}</div>
                    </div>
                    <div class="flex items-center gap-2">
                        <span class="px-2 py-0.5 rounded text-[11px] font-medium {{ $pair->is_active ? 'bg-emerald-500/15 text-emerald-400' : 'bg-slate-500/15 text-slate-400' }}">
                            {{ $pair->is_active ? 'Active' : 'Paused' }}
                        </span>
                        <button wire:click="togglePair({{ $pair->id }})"
                                wire:loading.attr="disabled"
                                class="px-2.5 py-1 rounded-lg text-xs font-medium transition {{ $pair->is_active ? 'bg-slate-200 dark:bg-[#0b1222] hover:bg-rose-500/15 text-slate-600 dark:text-slate-300 hover:text-rose-400 border border-slate-300 dark:border-[#1a2747]' : 'bg-blue-600 hover:bg-blue-500 text-white' }}">
                            {{ $pair->is_active ? 'Pause' : 'Activate' }}
                        </button>
                    </div>
                </div>
            @endforeach
        </div>
    </div>
</div>
