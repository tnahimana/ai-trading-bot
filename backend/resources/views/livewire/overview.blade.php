<div class="space-y-6" wire:poll.5s>
    <div class="flex flex-wrap items-center justify-between gap-4">
        <div>
            <h1 class="text-xl font-semibold tracking-tight">Portfolio Overview</h1>
            <p class="text-xs text-slate-400 mt-0.5">Real-time Spot account telemetry, regime status &amp; risk-gated execution</p>
        </div>
        <span class="inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-semibold {{ $emergencyStop ? 'bg-rose-500/15 text-rose-400 border border-rose-500/30' : 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/30' }}">
            <span class="w-2 h-2 rounded-full {{ $emergencyStop ? 'bg-rose-400' : 'bg-emerald-400 animate-pulse' }}"></span>
            {{ $emergencyStop ? 'BOT HALTED (EMERGENCY STOP)' : 'BOT ENGINE STANDBY / ACTIVE' }}
        </span>
    </div>

    <!-- Top KPI Grid -->
    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <div class="p-5 rounded-2xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747] relative overflow-hidden">
            <div class="absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r from-blue-500 to-indigo-500"></div>
            <div class="text-[11px] text-slate-400 uppercase tracking-wider font-medium">Total Equity (USDT)</div>
            <div class="mt-2 text-2xl font-bold font-mono tabular-nums">${{ number_format((float) ($latestSnapshot->total_equity_usdt ?? 0), 2) }}</div>
            <div class="mt-1 text-[11px] text-slate-400">Spot 1x (No Leverage)</div>
        </div>

        <div class="p-5 rounded-2xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747] relative overflow-hidden">
            <div class="absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r from-cyan-500 to-blue-500"></div>
            <div class="text-[11px] text-slate-400 uppercase tracking-wider font-medium">Available Balance</div>
            <div class="mt-2 text-2xl font-bold font-mono tabular-nums">${{ number_format((float) ($latestSnapshot->available_balance_usdt ?? 0), 2) }}</div>
            <div class="mt-1 text-[11px] text-slate-400">Ready for allocation</div>
        </div>

        <div class="p-5 rounded-2xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747] relative overflow-hidden">
            @php
                $realized = (float) ($latestSnapshot->realized_pnl_cumulative ?? 0);
                $unrealized = (float) ($latestSnapshot->unrealized_pnl ?? 0);
            @endphp
            <div class="absolute inset-x-0 top-0 h-0.5 {{ $realized >= 0 ? 'bg-emerald-500' : 'bg-rose-500' }}"></div>
            <div class="text-[11px] text-slate-400 uppercase tracking-wider font-medium">Realized / Unrealized PnL</div>
            <div class="mt-2 text-xl font-bold font-mono tabular-nums {{ $realized >= 0 ? 'text-emerald-400' : 'text-rose-400' }}">
                ${{ number_format($realized, 2) }}
                <span class="text-xs text-slate-400 font-normal">/ ${{ number_format($unrealized, 2) }}</span>
            </div>
            <div class="mt-1 text-[11px] text-slate-400">{{ strtoupper($tradingMode) }} ledger</div>
        </div>

        <div class="p-5 rounded-2xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747] relative overflow-hidden">
            <div class="absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r from-rose-500 to-amber-500"></div>
            <div class="text-[11px] text-slate-400 uppercase tracking-wider font-medium">Max Drawdown / Fees</div>
            <div class="mt-2 text-xl font-bold font-mono tabular-nums text-rose-400">
                {{ number_format((float) ($latestSnapshot->drawdown_pct ?? 0), 2) }}%
                <span class="text-xs text-slate-400 font-normal">/ ${{ number_format((float) $totalFees, 2) }}</span>
            </div>
            <div class="mt-1 text-[11px] text-slate-400">10.0% circuit breaker limit</div>
        </div>
    </div>

    <!-- Active Positions + AI Regime/Confidence Panel -->
    <div class="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div class="lg:col-span-2 p-5 rounded-2xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
            <div class="flex items-center justify-between mb-4">
                <h2 class="text-sm font-semibold">Active Positions ({{ $openPositions->count() }})</h2>
                <a href="{{ route('dashboard.terminal') }}" wire:navigate class="text-xs text-blue-400 hover:text-blue-300">Open Terminal →</a>
            </div>
            @if ($actionMessage)
                <div class="mb-3 p-2.5 rounded-lg text-xs {{ $actionError ? 'bg-rose-500/15 border border-rose-500/30 text-rose-400' : 'bg-emerald-500/15 border border-emerald-500/30 text-emerald-400' }}">
                    {{ $actionMessage }}
                </div>
            @endif
            @if ($openPositions->isEmpty())
                <div class="py-8 text-center text-sm text-slate-400">
                    No open positions in {{ strtoupper($tradingMode) }} mode.
                </div>
            @else
                <div class="overflow-x-auto">
                    <table class="w-full text-xs text-left">
                        <thead class="text-[11px] uppercase tracking-wider text-slate-400 border-b border-slate-200 dark:border-[#1a2747]">
                            <tr>
                                <th class="py-2.5">Pair</th>
                                <th class="py-2.5">Qty</th>
                                <th class="py-2.5">Entry</th>
                                <th class="py-2.5">SL / TP</th>
                                <th class="py-2.5">Unrealized PnL</th>
                                <th class="py-2.5 text-right">Action</th>
                            </tr>
                        </thead>
                        <tbody class="divide-y divide-slate-200 dark:divide-[#1a2747] tabular-nums">
                            @foreach ($openPositions as $pos)
                                <tr class="hover:bg-slate-50 dark:hover:bg-[#111b33]/50 transition">
                                    <td class="py-3 font-semibold text-slate-900 dark:text-slate-100">{{ $pos->symbol }}</td>
                                    <td class="py-3 font-mono">{{ number_format((float) $pos->quantity, 6) }}</td>
                                    <td class="py-3 font-mono">${{ number_format((float) $pos->entry_price, 2) }}</td>
                                    <td class="py-3 font-mono text-slate-400">${{ number_format((float) $pos->stop_loss_price, 2) }} / ${{ number_format((float) $pos->take_profit_price, 2) }}</td>
                                    <td class="py-3 font-mono font-medium {{ (float) $pos->unrealized_pnl >= 0 ? 'text-emerald-400' : 'text-rose-400' }}">
                                        ${{ number_format((float) $pos->unrealized_pnl, 2) }}
                                    </td>
                                    <td class="py-3 text-right">
                                        <button wire:click="terminatePosition({{ $pos->id }})"
                                                wire:confirm="Close {{ $pos->symbol }} position at market price?"
                                                class="px-2.5 py-1 rounded-lg bg-rose-600/90 hover:bg-rose-500 text-white text-[11px] font-semibold transition">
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

        <div class="p-5 rounded-2xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747] flex flex-col justify-between space-y-5">
            @php
                $regimeConfPct = $latestRegime ? round((float) $latestRegime->confidence * 100) : 0;
                $strokeDash = round(2 * 3.14159 * 36);
                $strokeOffset = round($strokeDash * (1 - ($regimeConfPct / 100)));
            @endphp
            <div>
                <div class="text-[11px] text-slate-400 uppercase tracking-wider font-medium">Market Regime &amp; Confidence</div>
                <div class="mt-4 flex items-center gap-4">
                    <div class="relative w-20 h-20 shrink-0">
                        <svg class="w-20 h-20 -rotate-90" viewBox="0 0 84 84">
                            <circle cx="42" cy="42" r="36" stroke="#1a2747" stroke-width="6" fill="none" />
                            <circle cx="42" cy="42" r="36" stroke="#10b981" stroke-width="6" fill="none"
                                    stroke-linecap="round"
                                    stroke-dasharray="{{ $strokeDash }}"
                                    stroke-dashoffset="{{ $strokeOffset }}" />
                        </svg>
                        <div class="absolute inset-0 flex items-center justify-center font-mono text-sm font-bold text-emerald-400">
                            {{ $regimeConfPct }}%
                        </div>
                    </div>
                    <div>
                        <div class="text-base font-bold uppercase tracking-wide text-blue-400">
                            {{ str_replace('_', ' ', $latestRegime->regime ?? 'Awaiting Market Data') }}
                        </div>
                        <div class="text-xs text-slate-400 mt-1">
                            Trend ADX: <span class="font-mono text-slate-200">{{ number_format((float) ($latestRegime->trend_strength ?? 0), 1) }}</span>
                        </div>
                    </div>
                </div>
            </div>

            <div class="pt-4 border-t border-slate-200 dark:border-[#1a2747]">
                <div class="text-[11px] text-slate-400 uppercase tracking-wider font-medium">AI Champion Model</div>
                <div class="mt-1.5 text-sm font-semibold text-slate-100">
                    {{ $championModel->name ?? 'No Champion Deployed' }}
                </div>
                <div class="text-xs text-slate-400 mt-0.5">
                    {{ $championModel->target_definition ?? 'Awaiting chronological OOS training' }}
                </div>
            </div>
        </div>
    </div>
</div>
