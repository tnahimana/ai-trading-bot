<div class="space-y-6" wire:poll.5s>
    <div class="flex flex-wrap items-center justify-between gap-4">
        <div>
            <h1 class="text-xl font-semibold tracking-tight">Autonomous Trading Center</h1>
            <p class="text-xs text-slate-400 mt-0.5">24/7 market opportunity discovery, entry scoring, rejection diagnostics &amp; initiation timeline</p>
        </div>
        <div class="flex flex-wrap items-center gap-2">
            <button wire:click="togglePaperCounterTrend"
                    class="px-3.5 py-2 rounded-lg text-xs font-semibold transition {{ $paperCounterTrendEnabled ? 'bg-blue-600/20 border border-blue-500/40 text-blue-300 hover:bg-blue-600/30' : 'bg-slate-700/40 border border-slate-600 text-slate-300 hover:bg-slate-700/60' }}">
                Paper Counter-Trend: {{ $paperCounterTrendEnabled ? 'ON (50% Size)' : 'STRICT 1D' }}
            </button>
            <button wire:click="toggleAutoTrading"
                    class="px-4 py-2 rounded-lg text-xs font-semibold transition {{ $autoEnabled ? 'bg-amber-600 hover:bg-amber-500 text-white' : 'bg-emerald-600 hover:bg-emerald-500 text-white' }}">
                {{ $autoEnabled ? 'Pause Auto Trading' : 'Start Auto Paper Trading' }}
            </button>
        </div>
    </div>

    @if ($statusMessage)
        <div class="p-3 rounded-lg bg-blue-500/15 border border-blue-500/30 text-blue-300 text-xs">
            {{ $statusMessage }}
        </div>
    @endif

    <!-- Status & Telemetry KPIs -->
    <div class="grid grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
        <div class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
            <div class="text-slate-400">Engine Status / Mode</div>
            <div class="text-base font-bold font-mono mt-1 {{ $autoEnabled && !($risk->emergency_stop_active ?? false) ? 'text-emerald-400' : 'text-amber-400' }}">
                {{ ($risk->emergency_stop_active ?? false) ? 'EMERGENCY STOP' : ($autoEnabled ? 'ACTIVE' : 'PAUSED') }} • {{ strtoupper($tradingMode) }}
            </div>
            <div class="text-[11px] text-slate-400 mt-1">Worker: {{ strtoupper($latestScan->worker_status ?? 'standby') }}</div>
        </div>

        <div class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
            <div class="text-slate-400">Monitored Pairs / Scan</div>
            <div class="text-base font-bold font-mono mt-1">{{ $monitoredPairs }} Pairs</div>
            <div class="text-[11px] text-slate-400 font-mono mt-1">Last: {{ $latestScan->scanned_at ?? 'Pending' }}</div>
        </div>

        <div class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
            <div class="text-slate-400">Scan Funnel (Last Cycle)</div>
            <div class="text-base font-bold font-mono mt-1">
                {{ $latestScan->opportunities_discovered ?? 0 }} Disc • {{ $latestScan->opportunities_approved ?? 0 }} App • {{ $latestScan->opportunities_rejected ?? 0 }} Rej
            </div>
            <div class="text-[11px] text-slate-400 mt-1">Waiting: {{ $latestScan->opportunities_waiting ?? 0 }} | Executed: {{ $latestScan->orders_executed ?? 0 }}</div>
        </div>

        <div class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
            <div class="text-slate-400">Available Capital / Exposure</div>
            <div class="text-base font-bold font-mono mt-1">${{ number_format($availableCapital, 2) }}</div>
            <div class="text-[11px] text-slate-400 font-mono mt-1">Exposure: {{ number_format($exposurePct, 1) }}% (Max 40%)</div>
        </div>
    </div>

    <!-- Live Opportunity & Rejection Table -->
    <div class="p-5 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747] overflow-x-auto">
        <h2 class="text-sm font-semibold mb-3">Live Opportunity &amp; Rejection Diagnostics</h2>
        @if ($opportunities->isEmpty())
            <p class="text-xs text-slate-400">Awaiting next autonomous scan cycle.</p>
        @else
            <table class="w-full text-xs text-left min-w-[820px]">
                <thead class="text-[11px] uppercase tracking-wider text-slate-400 border-b border-slate-200 dark:border-[#1a2747]">
                    <tr>
                        <th class="py-2 pr-3">Pair</th>
                        <th class="py-2 pr-3">Module / Strategy</th>
                        <th class="py-2 pr-3">Regime</th>
                        <th class="py-2 pr-3">Score</th>
                        <th class="py-2 pr-3">AI Prob</th>
                        <th class="py-2 pr-3">Exp Net</th>
                        <th class="py-2 pr-3">State / Code</th>
                        <th class="py-2">Reason</th>
                    </tr>
                </thead>
                <tbody class="divide-y divide-slate-200 dark:divide-[#1a2747]">
                    @foreach ($opportunities as $opp)
                        <tr>
                            <td class="py-2 pr-3 font-semibold">{{ $opp->symbol }}</td>
                            <td class="py-2 pr-3 font-mono text-slate-400">{{ $opp->strategy_code }}</td>
                            <td class="py-2 pr-3">{{ str_replace('_', ' ', $opp->market_regime) }}</td>
                            <td class="py-2 pr-3 font-mono tabular-nums">{{ number_format((float) $opp->opportunity_score, 1) }}/100</td>
                            <td class="py-2 pr-3 font-mono tabular-nums">{{ number_format((float) $opp->ai_probability * 100, 1) }}%</td>
                            <td class="py-2 pr-3 font-mono tabular-nums">{{ number_format((float) $opp->expected_net_return * 100, 2) }}%</td>
                            <td class="py-2 pr-3">
                                <span class="px-2 py-0.5 rounded text-[10px] font-semibold bg-amber-500/15 text-amber-400">
                                    {{ $opp->rejection_code }}
                                </span>
                            </td>
                            <td class="py-2 text-slate-400 max-w-xs truncate" title="{{ $opp->rejection_reason }}">{{ $opp->rejection_reason }}</td>
                        </tr>
                    @endforeach
                </tbody>
            </table>
        @endif
    </div>

    <!-- Trade Initiation Timeline -->
    <div class="p-5 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
        <h2 class="text-sm font-semibold mb-3">Trade Initiation Timeline ({{ strtoupper($tradingMode) }})</h2>
        @if ($timeline->isEmpty())
            <p class="text-xs text-slate-400">No executed autonomous signals recorded yet.</p>
        @else
            <div class="space-y-2 text-xs">
                @foreach ($timeline as $sig)
                    <div class="p-3 rounded-lg bg-slate-100 dark:bg-[#111b33] flex flex-wrap items-center justify-between gap-2">
                        <div>
                            <span class="font-semibold text-emerald-400">{{ $sig->symbol }} {{ $sig->signal }}</span>
                            <span class="text-slate-400 ml-2">{{ $sig->strategy_name ?? 'Strategy' }} ({{ str_replace('_', ' ', $sig->market_regime ?? '-') }})</span>
                            <span class="font-mono text-slate-400 ml-2">Entry ${{ number_format((float) $sig->entry_price, 2) }} • SL ${{ number_format((float) $sig->stop_loss_price, 2) }} • TP ${{ number_format((float) $sig->take_profit_price, 2) }}</span>
                        </div>
                        <span class="font-mono text-slate-400">{{ $sig->created_at }}</span>
                    </div>
                @endforeach
            </div>
        @endif
    </div>
</div>
