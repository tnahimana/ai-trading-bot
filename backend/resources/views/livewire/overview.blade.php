<div class="space-y-6">
    <div class="flex items-center justify-between">
        <h1 class="text-xl font-semibold tracking-tight">Portfolio Overview</h1>
        <span class="px-3 py-1 rounded-full text-xs font-medium {{ $emergencyStop ? 'bg-rose-500/20 text-rose-400 border border-rose-500/30' : 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30' }}">
            {{ $emergencyStop ? 'BOT HALTED (EMERGENCY STOP)' : 'BOT ENGINE STANDBY / ACTIVE' }}
        </span>
    </div>

    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <div class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
            <div class="text-xs text-slate-400 uppercase">Total Equity (USDT)</div>
            <div class="mt-1 text-2xl font-bold font-mono">${{ number_format((float) ($latestSnapshot->total_equity_usdt ?? 0), 2) }}</div>
        </div>
        <div class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
            <div class="text-xs text-slate-400 uppercase">Available Balance</div>
            <div class="mt-1 text-2xl font-bold font-mono">${{ number_format((float) ($latestSnapshot->available_balance_usdt ?? 0), 2) }}</div>
        </div>
        <div class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
            <div class="text-xs text-slate-400 uppercase">Realized / Unrealized PnL</div>
            @php
                $realized = (float) ($latestSnapshot->realized_pnl_cumulative ?? 0);
                $unrealized = (float) ($latestSnapshot->unrealized_pnl ?? 0);
            @endphp
            <div class="mt-1 text-lg font-bold font-mono {{ $realized >= 0 ? 'text-emerald-400' : 'text-rose-400' }}">
                ${{ number_format($realized, 2) }} <span class="text-xs text-slate-400">/ ${{ number_format($unrealized, 2) }}</span>
            </div>
        </div>
        <div class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
            <div class="text-xs text-slate-400 uppercase">Max Drawdown / Fees</div>
            <div class="mt-1 text-lg font-bold font-mono text-rose-400">
                {{ number_format((float) ($latestSnapshot->drawdown_pct ?? 0), 2) }}%
                <span class="text-xs text-slate-400">/ ${{ number_format((float) $totalFees, 2) }}</span>
            </div>
        </div>
    </div>

    <div class="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div class="lg:col-span-2 p-5 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
            <h2 class="text-sm font-semibold mb-3">Active Positions ({{ $openPositions->count() }})</h2>
            @if ($actionMessage)
                <div class="mb-3 p-2.5 rounded-lg text-xs {{ $actionError ? 'bg-rose-500/15 border border-rose-500/30 text-rose-400' : 'bg-emerald-500/15 border border-emerald-500/30 text-emerald-400' }}">
                    {{ $actionMessage }}
                </div>
            @endif
            @if ($openPositions->isEmpty())
                <p class="text-sm text-slate-400">No open positions in {{ strtoupper($tradingMode) }} mode.</p>
            @else
                <div class="overflow-x-auto">
                    <table class="w-full text-xs text-left">
                        <thead class="text-slate-400 border-b border-slate-200 dark:border-[#1a2747]">
                            <tr>
                                <th class="py-2">Pair</th>
                                <th class="py-2">Qty</th>
                                <th class="py-2">Entry</th>
                                <th class="py-2">SL / TP</th>
                                <th class="py-2">Unrealized PnL</th>
                                <th class="py-2 text-right">Action</th>
                            </tr>
                        </thead>
                        <tbody class="divide-y divide-slate-200 dark:divide-[#1a2747]">
                            @foreach ($openPositions as $pos)
                                <tr>
                                    <td class="py-2 font-semibold">{{ $pos->symbol }}</td>
                                    <td class="py-2 font-mono">{{ number_format((float) $pos->quantity, 6) }}</td>
                                    <td class="py-2 font-mono">${{ number_format((float) $pos->entry_price, 2) }}</td>
                                    <td class="py-2 font-mono">${{ number_format((float) $pos->stop_loss_price, 2) }} / ${{ number_format((float) $pos->take_profit_price, 2) }}</td>
                                    <td class="py-2 font-mono {{ (float) $pos->unrealized_pnl >= 0 ? 'text-emerald-400' : 'text-rose-400' }}">
                                        ${{ number_format((float) $pos->unrealized_pnl, 2) }}
                                    </td>
                                    <td class="py-2 text-right">
                                        <button wire:click="terminatePosition({{ $pos->id }})"
                                                wire:confirm="Close {{ $pos->symbol }} position at market price?"
                                                class="px-2.5 py-1 rounded bg-rose-600 hover:bg-rose-500 text-white text-[11px] font-semibold">
                                            Terminate
                                        </button>
                                    </td>
                                </tr>
                            @endforeach
                        </tbody>
                    </table>
                </div>
            @endif
        </div>

        <div class="p-5 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747] space-y-4">
            <div>
                <div class="text-xs text-slate-400 uppercase">Market Regime</div>
                <div class="mt-1 text-base font-semibold text-blue-400">
                    {{ $latestRegime->regime ?? 'Awaiting Market Data' }}
                </div>
            </div>
            <div>
                <div class="text-xs text-slate-400 uppercase">AI Champion Model</div>
                <div class="mt-1 text-base font-semibold">
                    {{ $championModel->name ?? 'No Champion Deployed' }}
                </div>
            </div>
        </div>
    </div>
</div>
