<div wire:poll.5s class="space-y-6">
    <div class="flex flex-wrap items-center justify-between gap-4">
        <div>
            <h1 class="text-2xl font-bold tracking-tight">NEXUS ALPHA Intelligence Center</h1>
            <p class="text-sm text-slate-400">Multi-agent autonomous market intelligence across Forex & Binance Spot (paper mode)</p>
        </div>

        <div class="flex flex-wrap items-center gap-2">
            <span class="px-3 py-1 rounded-full text-xs font-semibold uppercase {{ $liveLocked ? 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/30' : 'bg-rose-500/15 text-rose-400' }}">
                {{ $liveLocked ? 'LIVE LOCKED OFF' : 'LIVE UNLOCKED' }}
            </span>
            <span class="px-3 py-1 rounded-full text-xs font-semibold uppercase bg-blue-500/15 text-blue-400 border border-blue-500/30">
                {{ strtoupper($mode) }} · {{ strtoupper($scope) }}
            </span>
            @if(auth()->user()?->hasRole(\App\Enums\UserRole::ADMIN, \App\Enums\UserRole::TRADER))
                @if($enabled)
                    <button wire:click="setAgentEnabled('false')" class="px-3 py-1.5 rounded-xl text-xs font-semibold bg-amber-500/20 text-amber-300 border border-amber-500/40 hover:bg-amber-500/30">
                        Pause Entries
                    </button>
                @else
                    <button wire:click="setAgentEnabled('true')" class="px-3 py-1.5 rounded-xl text-xs font-semibold bg-emerald-600 text-white hover:bg-emerald-500">
                        Start Paper Agent
                    </button>
                @endif
                <button wire:click="setMode('observation')" class="px-3 py-1.5 rounded-xl text-xs font-semibold border border-slate-300 dark:border-[#1a2747] hover:bg-slate-100 dark:hover:bg-[#111b33]">
                    Observation-Only
                </button>
                <button wire:click="setMarketScope('multi')" class="px-3 py-1.5 rounded-xl text-xs font-semibold border border-slate-300 dark:border-[#1a2747] hover:bg-slate-100 dark:hover:bg-[#111b33]">
                    Multi-Market
                </button>
                <button wire:click="setMarketScope('forex')" class="px-3 py-1.5 rounded-xl text-xs font-semibold border border-slate-300 dark:border-[#1a2747] hover:bg-slate-100 dark:hover:bg-[#111b33]">
                    Forex-Only
                </button>
                <button wire:click="setMarketScope('crypto')" class="px-3 py-1.5 rounded-xl text-xs font-semibold border border-slate-300 dark:border-[#1a2747] hover:bg-slate-100 dark:hover:bg-[#111b33]">
                    Crypto-Only
                </button>
                <button wire:click="triggerEmergencyStop" class="px-3 py-1.5 rounded-xl text-xs font-semibold bg-rose-600 text-white hover:bg-rose-500">
                    Emergency Stop
                </button>
            @endif
        </div>
    </div>

    @if($statusMessage)
        <div class="rounded-xl border border-blue-500/30 bg-blue-500/10 px-4 py-3 text-sm text-blue-300">
            {{ $statusMessage }}
        </div>
    @endif

    <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-4">
        <div class="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3">Autonomous Pipeline Timeline</div>
        <div class="grid grid-cols-2 sm:grid-cols-7 gap-2 text-center text-xs">
            @foreach(['Scanning', 'Analyzing', 'Evaluating', 'Risk checking', 'Executing', 'Monitoring', 'Learning'] as $stage)
                <div class="px-2 py-2 rounded-xl border {{ $enabled ? 'border-blue-500/30 bg-blue-500/10 text-blue-300' : 'border-slate-200 dark:border-[#1a2747] text-slate-400' }} font-medium">
                    {{ $stage }}
                </div>
            @endforeach
        </div>
    </div>

    <div class="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-4">
            <div class="text-xs text-slate-400">Agent Status</div>
            <div class="mt-1 text-xl font-bold {{ $enabled ? 'text-emerald-400' : 'text-amber-400' }}">
                {{ $enabled ? 'ACTIVE' : 'PAUSED' }}
            </div>
            <div class="mt-1 text-xs text-slate-500">
                Heartbeat: {{ $health?->last_heartbeat_at ? \Carbon\Carbon::parse($health->last_heartbeat_at)->diffForHumans() : 'Pending worker' }}
            </div>
        </div>
        <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-4">
            <div class="text-xs text-slate-400">Specialized Agents</div>
            <div class="mt-1 text-xl font-bold font-mono">{{ $agents->count() }}</div>
            <div class="mt-1 text-xs text-slate-500">Structured non-majority consensus</div>
        </div>
        <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-4">
            <div class="text-xs text-slate-400">Opportunities / Rejected</div>
            <div class="mt-1 text-xl font-bold font-mono">{{ $opportunitiesCount }} / {{ $rejectedCount }}</div>
            <div class="mt-1 text-xs text-slate-500">Tracked for shadow review</div>
        </div>
        <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-4">
            <div class="text-xs text-slate-400">AI Operating Cost Today</div>
            <div class="mt-1 text-xl font-bold font-mono">${{ number_format($costToday, 4) }}</div>
            <div class="mt-1 text-xs text-slate-500">Quant-first + cached LLM</div>
        </div>
    </div>

    <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div class="lg:col-span-2 rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-5">
            <h2 class="text-base font-semibold mb-4">Real-Time AI Decision Feed</h2>
            <div class="overflow-x-auto">
                <table class="w-full text-sm">
                    <thead>
                        <tr class="text-left text-xs uppercase text-slate-400 border-b border-slate-200 dark:border-[#1a2747]">
                            <th class="py-2 pr-3">Instrument</th>
                            <th class="py-2 pr-3">Strategy</th>
                            <th class="py-2 pr-3">Score</th>
                            <th class="py-2 pr-3">P(Win)</th>
                            <th class="py-2 pr-3">Net Exp</th>
                            <th class="py-2 pr-3">Decision</th>
                            <th class="py-2">Reason</th>
                        </tr>
                    </thead>
                    <tbody class="divide-y divide-slate-200/60 dark:divide-[#1a2747]/60">
                        @forelse($decisions as $dec)
                            <tr>
                                <td class="py-2.5 pr-3 font-mono font-semibold">{{ $dec->instrument }}</td>
                                <td class="py-2.5 pr-3 font-mono text-xs">{{ $dec->strategy_identifier }}</td>
                                <td class="py-2.5 pr-3 font-mono">{{ number_format((float) $dec->opportunity_score, 1) }}</td>
                                <td class="py-2.5 pr-3 font-mono">{{ number_format((float) $dec->calibrated_probability * 100, 1) }}%</td>
                                <td class="py-2.5 pr-3 font-mono">${{ number_format((float) $dec->expected_net_return, 2) }}</td>
                                <td class="py-2.5 pr-3">
                                    <span class="px-2 py-0.5 rounded text-xs font-semibold {{ in_array($dec->trading_direction, ['BUY', 'OPEN_LONG', 'OPEN_SHORT']) ? 'bg-emerald-500/15 text-emerald-400' : 'bg-slate-500/15 text-slate-300' }}">
                                        {{ $dec->trading_direction }}
                                    </span>
                                </td>
                                <td class="py-2.5 text-xs text-slate-400">{{ $dec->decision_explanation }}</td>
                            </tr>
                        @empty
                            <tr>
                                <td colspan="7" class="py-8 text-center text-slate-400">No NEXUS ALPHA decisions recorded yet.</td>
                            </tr>
                        @endforelse
                    </tbody>
                </table>
            </div>
        </div>

        <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-5">
            <h2 class="text-base font-semibold mb-3">Registered Agent Modules</h2>
            <div class="space-y-2 text-xs">
                @foreach($agents as $ag)
                    <div class="p-2.5 rounded-xl bg-slate-100/70 dark:bg-[#111b33] flex items-center justify-between gap-2">
                        <div>
                            <div class="font-semibold">{{ $ag->name }}</div>
                            <div class="text-slate-400">{{ $ag->role }}</div>
                        </div>
                        <span class="px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-400 font-semibold">v{{ $ag->version }}</span>
                    </div>
                @endforeach
            </div>
        </div>
    </div>
</div>
