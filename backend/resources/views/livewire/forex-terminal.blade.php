<div wire:poll.5s class="space-y-6">
    <div class="flex flex-wrap items-center justify-between gap-4">
        <div>
            <h1 class="text-2xl font-bold tracking-tight">Forex Trading Terminal</h1>
            <p class="text-sm text-slate-400">Multi-market FX execution monitor with session liquidity, currency strength, and news protection</p>
        </div>

        <div class="flex items-center gap-3">
            <span class="px-3 py-1 rounded-full text-xs font-semibold uppercase tracking-wider {{ $liveEnabled ? 'bg-rose-500/15 text-rose-400 border border-rose-500/30' : 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/30' }}">
                {{ $liveEnabled ? 'LIVE LOCKED OFF' : strtoupper($forexMode) . ' MODE' }}
            </span>

            <span class="px-3 py-1 rounded-full text-xs font-semibold {{ $sessionStatus['tradable'] ? 'bg-blue-500/15 text-blue-400 border border-blue-500/30' : 'bg-amber-500/15 text-amber-400 border border-amber-500/30' }}">
                {{ $sessionStatus['session'] }}
            </span>

            @if(auth()->user()?->hasRole(\App\Enums\UserRole::ADMIN, \App\Enums\UserRole::TRADER))
                <button wire:click="toggleForexTrading"
                        class="px-4 py-2 rounded-xl text-xs font-semibold transition {{ $forexEnabled ? 'bg-amber-500/20 text-amber-300 border border-amber-500/40 hover:bg-amber-500/30' : 'bg-emerald-600 text-white hover:bg-emerald-500' }}">
                    {{ $forexEnabled ? 'Pause Forex Auto-Trading' : 'Start Forex Auto-Trading' }}
                </button>
            @endif
        </div>
    </div>

    @if($statusMessage)
        <div class="rounded-xl border border-blue-500/30 bg-blue-500/10 px-4 py-3 text-sm text-blue-300">
            {{ $statusMessage }}
        </div>
    @endif

    <div class="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-4">
            <div class="text-xs text-slate-400">Forex Paper Equity</div>
            <div class="mt-1 text-2xl font-bold font-mono">${{ number_format((float) ($account->equity_usd ?? 1000), 2) }}</div>
            <div class="mt-1 text-xs text-slate-500">Initial: ${{ number_format((float) ($account->initial_balance_usd ?? 1000), 2) }}</div>
        </div>
        <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-4">
            <div class="text-xs text-slate-400">Available Margin</div>
            <div class="mt-1 text-2xl font-bold font-mono">${{ number_format((float) ($account->available_balance_usd ?? 1000), 2) }}</div>
            <div class="mt-1 text-xs text-slate-500">Max Leverage: 1.0x</div>
        </div>
        <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-4">
            <div class="text-xs text-slate-400">Realized Forex PnL</div>
            @php $pnl = (float) ($account->realized_pnl_usd ?? 0); @endphp
            <div class="mt-1 text-2xl font-bold font-mono {{ $pnl >= 0 ? 'text-emerald-400' : 'text-rose-400' }}">
                {{ $pnl >= 0 ? '+' : '' }}${{ number_format($pnl, 2) }}
            </div>
            <div class="mt-1 text-xs text-slate-500">Max Drawdown: {{ number_format((float) ($account->max_drawdown_pct ?? 0), 2) }}%</div>
        </div>
        <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-4">
            <div class="text-xs text-slate-400">Selected Pair</div>
            <div class="mt-1 text-2xl font-bold font-mono">{{ $selectedInstrument->symbol ?? 'EUR/USD' }}</div>
            <div class="mt-1 text-xs text-slate-500">
                Spread: {{ number_format((float) ($selectedInstrument->spread_pips ?? 1.2), 2) }} pips
            </div>
        </div>
    </div>

    <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div class="lg:col-span-2 rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-5">
            <div class="flex items-center justify-between mb-4">
                <h2 class="text-base font-semibold">Major Forex Pairs (Bid / Ask / Spread)</h2>
                <span class="text-xs text-slate-400">Auto-refreshes every 5s</span>
            </div>
            <div class="overflow-x-auto">
                <table class="w-full text-sm">
                    <thead>
                        <tr class="text-left text-xs uppercase text-slate-400 border-b border-slate-200 dark:border-[#1a2747]">
                            <th class="py-2 pr-4">Pair</th>
                            <th class="py-2 pr-4">Bid</th>
                            <th class="py-2 pr-4">Ask</th>
                            <th class="py-2 pr-4">Spread (Pips)</th>
                            <th class="py-2 pr-4">Shorting</th>
                            <th class="py-2 text-right">Action</th>
                        </tr>
                    </thead>
                    <tbody class="divide-y divide-slate-200/60 dark:divide-[#1a2747]/60">
                        @forelse($instruments as $inst)
                            <tr class="{{ $selectedSymbol === $inst->symbol ? 'bg-blue-500/10' : '' }}">
                                <td class="py-2.5 pr-4 font-mono font-semibold">{{ $inst->symbol }}</td>
                                <td class="py-2.5 pr-4 font-mono">{{ number_format((float) ($inst->last_bid ?? 0), $inst->quote_currency === 'JPY' ? 3 : 5) }}</td>
                                <td class="py-2.5 pr-4 font-mono">{{ number_format((float) ($inst->last_ask ?? 0), $inst->quote_currency === 'JPY' ? 3 : 5) }}</td>
                                <td class="py-2.5 pr-4 font-mono text-slate-300">{{ number_format((float) ($inst->spread_pips ?? 0), 2) }}</td>
                                <td class="py-2.5 pr-4">
                                    <span class="px-2 py-0.5 rounded text-xs {{ $inst->supports_short ? 'bg-emerald-500/15 text-emerald-400' : 'bg-slate-500/15 text-slate-400' }}">
                                        {{ $inst->supports_short ? 'Long / Short' : 'Long Only' }}
                                    </span>
                                </td>
                                <td class="py-2.5 text-right">
                                    <button wire:click="selectPair('{{ $inst->symbol }}')" class="text-xs text-blue-400 hover:text-blue-300 font-medium">
                                        Inspect
                                    </button>
                                </td>
                            </tr>
                        @empty
                            <tr>
                                <td colspan="6" class="py-6 text-center text-slate-400">No active Forex instruments configured.</td>
                            </tr>
                        @endforelse
                    </tbody>
                </table>
            </div>
        </div>

        <div class="space-y-6">
            <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-5">
                <h2 class="text-base font-semibold mb-3">Currency Strength Meter</h2>
                <div class="space-y-2.5">
                    @foreach($strengths as $row)
                        <div>
                            <div class="flex justify-between text-xs mb-1">
                                <span class="font-mono font-semibold">{{ $row->currency }}</span>
                                <span class="font-mono text-slate-400">{{ number_format((float) $row->strength_score, 1) }}</span>
                            </div>
                            <div class="h-2 rounded-full bg-slate-200 dark:bg-[#13203d] overflow-hidden">
                                <div class="h-full rounded-full {{ $row->strength_score >= 60 ? 'bg-emerald-500' : ($row->strength_score <= 40 ? 'bg-rose-500' : 'bg-blue-500') }}"
                                     style="width: {{ min(100, max(0, (float) $row->strength_score)) }}%"></div>
                            </div>
                        </div>
                    @endforeach
                </div>
            </div>

            <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-5">
                <div class="flex items-center justify-between mb-3">
                    <h2 class="text-base font-semibold">Upcoming Economic Events</h2>
                    <a href="{{ route('dashboard.economic-calendar') }}" wire:navigate class="text-xs text-blue-400 hover:underline">Full Calendar</a>
                </div>
                <div class="space-y-2 text-xs">
                    @forelse($upcomingEvents as $ev)
                        <div class="p-2.5 rounded-xl bg-slate-100/70 dark:bg-[#111b33] flex items-center justify-between gap-2">
                            <div>
                                <div class="font-semibold">{{ $ev->currency }} — {{ $ev->title }}</div>
                                <div class="text-slate-400">{{ \Carbon\Carbon::parse($ev->scheduled_utc)->format('M d H:i') }} UTC</div>
                            </div>
                            <span class="px-2 py-0.5 rounded uppercase font-semibold {{ $ev->impact === 'high' ? 'bg-rose-500/20 text-rose-400' : ($ev->impact === 'medium' ? 'bg-amber-500/20 text-amber-400' : 'bg-slate-500/20 text-slate-400') }}">
                                {{ $ev->impact }}
                            </span>
                        </div>
                    @empty
                        <div class="text-slate-400 py-3">No upcoming economic releases queued.</div>
                    @endforelse
                </div>
            </div>
        </div>
    </div>
</div>
