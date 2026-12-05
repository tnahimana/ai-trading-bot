<div wire:poll.5s class="space-y-6">
    <div class="flex flex-wrap items-center justify-between gap-4">
        <div>
            <h1 class="text-2xl font-bold tracking-tight">NEXUS BET AI — Sports Prediction &amp; Value Intelligence</h1>
            <p class="text-sm text-slate-400">Calibrated football probabilities, margin-adjusted odds comparison &amp; virtual simulation ({{ $timezone }})</p>
        </div>

        <div class="flex items-center gap-2">
            <span class="px-3 py-1 rounded-full text-xs font-semibold uppercase {{ $realMoneyLocked ? 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/30' : 'bg-rose-500/15 text-rose-400' }}">
                {{ $realMoneyLocked ? 'REAL-MONEY BETTING LOCKED OFF' : 'REAL-MONEY UNLOCKED' }}
            </span>
            <a href="{{ route('dashboard.sports.match') }}" wire:navigate class="px-3 py-1.5 rounded-xl text-xs font-semibold bg-blue-600 hover:bg-blue-500 text-white">
                Match Intelligence →
            </a>
        </div>
    </div>

    @if($statusMessage)
        <div class="rounded-xl border border-blue-500/30 bg-blue-500/10 px-4 py-3 text-sm text-blue-300">
            {{ $statusMessage }}
        </div>
    @endif

    <!-- Navigation Sections -->
    <div class="flex flex-wrap gap-1.5 p-2 rounded-2xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747] text-xs">
        @php
            $tabs = [
                'overview' => 'Sports Overview',
                'predictions' => "Today's Predictions",
                'matches' => 'Upcoming Matches',
                'odds' => 'Odds Comparison',
                'value' => 'Value Analysis',
                'accumulator' => 'Accumulator Calculator',
                'agents' => 'AI Agent Activity',
                'bankroll' => 'Virtual Bankroll',
                'models' => 'Model Management',
                'providers' => 'Data Providers',
                'settings' => 'Settings & Policy',
            ];
        @endphp
        @foreach($tabs as $key => $label)
            <button wire:click="setTab('{{ $key }}')"
                    class="px-3 py-1.5 rounded-xl font-medium transition {{ $activeTab === $key ? 'bg-blue-600 text-white' : 'text-slate-500 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-[#111b33]' }}">
                {{ $label }}
            </button>
        @endforeach
    </div>

    @if(in_array($activeTab, ['overview', 'predictions', 'matches', 'odds', 'value'], true))
        <div class="flex flex-wrap items-center gap-2.5 p-3 rounded-2xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747] text-xs">
            <select wire:model.live="filterCompetition" class="rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-2.5 py-1.5">
                <option value="all">All Competitions</option>
                @foreach($competitions as $comp)
                    <option value="{{ $comp->code }}">{{ $comp->name }} ({{ $comp->code }})</option>
                @endforeach
            </select>
            <select wire:model.live="filterMarket" class="rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-2.5 py-1.5">
                <option value="all">All Markets</option>
                <option value="1x2">1X2 Match Winner</option>
                <option value="over_under_25">Over/Under 2.5</option>
                <option value="btts">Both Teams To Score</option>
            </select>
            <input type="text" wire:model.live.debounce.300ms="searchTeam" placeholder="Search team name..." class="rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-3 py-1.5 min-w-[180px]">
            @if($filterCompetition !== 'all' || $filterMarket !== 'all' || trim($searchTeam) !== '')
                <button wire:click="resetFilters" class="px-2.5 py-1.5 rounded-lg bg-slate-200 dark:bg-[#111b33] hover:bg-slate-300 dark:hover:bg-[#1a2747] text-slate-300">Reset</button>
            @endif
        </div>
    @endif

    <!-- Top KPIs -->
    <div class="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-4">
            <div class="text-xs text-slate-400">Upcoming / Analyzed Matches</div>
            <div class="mt-1 text-2xl font-bold font-mono">{{ $fixtures->count() }}</div>
            <div class="mt-1 text-xs text-slate-500">{{ $competitions->where('is_enabled', true)->count() }} active competitions</div>
        </div>
        <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-4">
            <div class="text-xs text-slate-400">Qualifying Predictions</div>
            <div class="mt-1 text-2xl font-bold font-mono">{{ $predictions->where('quality_score', '>=', 55)->count() }}</div>
            <div class="mt-1 text-xs text-slate-500">Today ({{ $kigaliToday }}): {{ $todaysPredictions->count() }}</div>
        </div>
        <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-4">
            <div class="text-xs text-slate-400">Virtual Bankroll (Fixed Stake)</div>
            <div class="mt-1 text-2xl font-bold font-mono">${{ number_format((float) ($bankroll->current_balance ?? 1000), 2) }}</div>
            <div class="mt-1 text-xs text-slate-500">Max DD: {{ number_format((float) ($bankroll->max_drawdown_pct ?? 0), 2) }}%</div>
        </div>
        <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-4">
            <div class="text-xs text-slate-400">Champion Model</div>
            <div class="mt-1 text-lg font-bold font-mono">{{ $models->firstWhere('status', 'champion')->code ?? 'dixon_coles_v1' }}</div>
            <div class="mt-1 text-xs text-slate-500">Auto-deploy: OFF</div>
        </div>
    </div>

    @if($activeTab === 'matches')
        <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-5">
            <h2 class="text-base font-semibold mb-3">Upcoming &amp; Live Football Matches ({{ $fixtures->count() }})</h2>
            <div class="overflow-x-auto">
                <table class="w-full text-xs">
                    <thead>
                        <tr class="text-left uppercase text-slate-400 border-b border-slate-200 dark:border-[#1a2747]">
                            <th class="py-2 pr-3">Competition</th>
                            <th class="py-2 pr-3">Match</th>
                            <th class="py-2 pr-3">Kickoff (Africa/Kigali)</th>
                            <th class="py-2 pr-3">Status</th>
                            <th class="py-2 pr-3">Source</th>
                            <th class="py-2 text-right">Analysis</th>
                        </tr>
                    </thead>
                    <tbody class="divide-y divide-slate-200/60 dark:divide-[#1a2747]/60">
                        @forelse($fixtures as $fx)
                            <tr>
                                <td class="py-2.5 pr-3 font-mono font-semibold">{{ $fx->competition_code }}</td>
                                <td class="py-2.5 pr-3 font-medium">{{ $fx->home_team }} vs {{ $fx->away_team }}</td>
                                <td class="py-2.5 pr-3 font-mono text-slate-400">{{ \Carbon\Carbon::parse($fx->kickoff_utc, 'UTC')->setTimezone('Africa/Kigali')->format('Y-m-d H:i') }} CAT</td>
                                <td class="py-2.5 pr-3"><span class="px-2 py-0.5 rounded uppercase bg-blue-500/15 text-blue-400 font-semibold">{{ $fx->status }}</span></td>
                                <td class="py-2.5 pr-3 text-slate-400">{{ $fx->provider_source ?? '—' }}</td>
                                <td class="py-2.5 text-right">
                                    <a href="{{ route('dashboard.sports.match', ['fixtureUid' => $fx->fixture_uid]) }}" wire:navigate class="text-blue-400 hover:underline">Inspect →</a>
                                </td>
                            </tr>
                        @empty
                            <tr><td colspan="6" class="py-8 text-center text-slate-400">No upcoming fixtures synchronized yet.</td></tr>
                        @endforelse
                    </tbody>
                </table>
            </div>
        </div>
    @elseif($activeTab === 'odds')
        <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-5">
            <h2 class="text-base font-semibold mb-3">Bookmaker Odds vs. Model Fair Odds</h2>
            <div class="overflow-x-auto">
                <table class="w-full text-xs">
                    <thead>
                        <tr class="text-left uppercase text-slate-400 border-b border-slate-200 dark:border-[#1a2747]">
                            <th class="py-2 pr-3">Match</th>
                            <th class="py-2 pr-3">Market / Outcome</th>
                            <th class="py-2 pr-3">Model Prob</th>
                            <th class="py-2 pr-3">Fair Odds</th>
                            <th class="py-2 pr-3">Bookmaker Odds</th>
                            <th class="py-2">Implied / Edge</th>
                        </tr>
                    </thead>
                    <tbody class="divide-y divide-slate-200/60 dark:divide-[#1a2747]/60">
                        @forelse($predictions as $p)
                            @php
                                $bookOdds = $p->bookmaker_odds ? (float) $p->bookmaker_odds : null;
                                $impliedProb = ($bookOdds && $bookOdds > 1.0) ? (1.0 / $bookOdds) : null;
                                $edge = $impliedProb !== null ? ((float) $p->model_probability - $impliedProb) : null;
                            @endphp
                            <tr>
                                <td class="py-2 pr-3 font-medium">{{ $p->home_team ? "{$p->home_team} vs {$p->away_team}" : $p->fixture_uid }}</td>
                                <td class="py-2 pr-3">{{ strtoupper($p->market_code) }}: {{ $p->predicted_outcome }}</td>
                                <td class="py-2 pr-3 font-mono">{{ number_format((float) $p->model_probability * 100, 1) }}%</td>
                                <td class="py-2 pr-3 font-mono text-blue-400">{{ number_format((float) $p->fair_odds, 2) }}</td>
                                <td class="py-2 pr-3 font-mono text-slate-400">{{ $bookOdds ? number_format($bookOdds, 2) : 'Awaiting Odds API Key' }}</td>
                                <td class="py-2 font-mono">
                                    @if($impliedProb !== null)
                                        {{ number_format($impliedProb * 100, 1) }}%
                                        <span class="{{ $edge >= 0 ? 'text-emerald-400' : 'text-rose-400' }}">({{ $edge >= 0 ? '+' : '' }}{{ number_format($edge * 100, 1) }}%)</span>
                                    @else
                                        <span class="text-slate-500">—</span>
                                    @endif
                                </td>
                            </tr>
                        @empty
                            <tr><td colspan="6" class="py-8 text-center text-slate-400">No odds comparison rows available yet.</td></tr>
                        @endforelse
                    </tbody>
                </table>
            </div>
        </div>
    @elseif($activeTab === 'value')
        <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-5 space-y-3">
            <h2 class="text-base font-semibold">Expected Value (EV) Opportunities ({{ $valuePredictions->count() }})</h2>
            <p class="text-xs text-slate-400">Value bets are only published when live bookmaker odds are present AND the model beats the de-vigged market benchmark LogLoss (`MarketReliabilityGuard`).</p>
            @if($valuePredictions->isEmpty())
                <div class="py-8 text-center text-sm text-slate-400">
                    No qualifying positive-EV bets currently active. Configure `The Odds API` key in Data Providers to compare live bookmaker prices against fair odds.
                </div>
            @endif
        </div>
    @elseif($activeTab === 'accumulator')
        <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-5 space-y-4">
            <h2 class="text-base font-semibold">Educational Accumulator &amp; Correlation Analyzer</h2>
            <p class="text-xs text-amber-400">Accumulators have lower joint win probabilities than individual selections and must never be used to chase losses.</p>
            <div class="grid grid-cols-1 md:grid-cols-5 gap-3 text-xs">
                <div><label class="block text-slate-400 mb-1">Leg 1 Odds</label><input type="number" step="0.01" wire:model.live="accLeg1Odds" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-3 py-2 font-mono"></div>
                <div><label class="block text-slate-400 mb-1">Leg 1 Prob (0-1)</label><input type="number" step="0.01" wire:model.live="accLeg1Prob" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-3 py-2 font-mono"></div>
                <div><label class="block text-slate-400 mb-1">Leg 2 Odds</label><input type="number" step="0.01" wire:model.live="accLeg2Odds" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-3 py-2 font-mono"></div>
                <div><label class="block text-slate-400 mb-1">Leg 2 Prob (0-1)</label><input type="number" step="0.01" wire:model.live="accLeg2Prob" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-3 py-2 font-mono"></div>
                <div><label class="block text-slate-400 mb-1">Virtual Stake ($)</label><input type="number" step="1" wire:model.live="accStake" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-3 py-2 font-mono"></div>
            </div>
            <label class="inline-flex items-center gap-2 text-xs text-slate-300">
                <input type="checkbox" wire:model.live="accSameMatch"> Same-match / correlated selections (applies 15% correlation penalty)
            </label>
            <div class="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs pt-2">
                <div class="p-3 rounded-xl bg-slate-100/70 dark:bg-[#111b33]">Combined Odds: <span class="font-mono font-bold">{{ $combinedOdds }}</span></div>
                <div class="p-3 rounded-xl bg-slate-100/70 dark:bg-[#111b33]">Joint Win Prob: <span class="font-mono font-bold">{{ number_format($jointProb * 100, 2) }}%</span></div>
                <div class="p-3 rounded-xl bg-slate-100/70 dark:bg-[#111b33]">Theoretical EV: <span class="font-mono font-bold {{ $accEv >= 0 ? 'text-emerald-400' : 'text-rose-400' }}">{{ number_format($accEv * 100, 2) }}%</span></div>
                <div class="p-3 rounded-xl bg-slate-100/70 dark:bg-[#111b33]">Virtual Payout: <span class="font-mono font-bold">${{ number_format($potentialPayout, 2) }}</span></div>
            </div>
            <div class="pt-3 border-t border-slate-200 dark:border-[#1a2747] flex flex-wrap items-center gap-3">
                <select wire:model="comboLegs" class="rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-3 py-1.5 text-xs">
                    <option value="2">2-Leg Combo</option>
                    <option value="3">3-Leg Combo</option>
                </select>
                <button wire:click="suggestComboPredictions" class="px-4 py-1.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold">Auto-Suggest Combo Predictions</button>
            </div>
            @if(!empty($suggestedCombo))
                <div class="rounded-xl border border-blue-500/30 bg-blue-500/10 p-4 space-y-2 text-xs">
                    <div class="flex flex-wrap items-center justify-between gap-2">
                        <div class="font-semibold text-blue-300">Suggested Combo — Combined Odds: {{ $suggestedCombo['combined_odds'] }} · Joint Prob: {{ $suggestedCombo['joint_prob_pct'] }}%</div>
                        @if(auth()->user()?->hasRole(\App\Enums\UserRole::ADMIN, \App\Enums\UserRole::TRADER))
                            <button wire:click="placeSuggestedComboVirtualBet" class="px-3 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold">
                                Place Virtual Combo Bet (${{ number_format($accStake, 2) }})
                            </button>
                        @endif
                    </div>
                    <div class="grid grid-cols-1 md:grid-cols-3 gap-2">
                        @foreach($suggestedCombo['legs'] as $leg)
                            <div class="p-2.5 rounded-lg bg-white/80 dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
                                <div class="font-semibold">{{ $leg['fixture'] }}</div>
                                <div class="text-slate-400">{{ $leg['competition'] }} · {{ strtoupper($leg['market']) }}: {{ $leg['outcome'] }} ({{ $leg['probability'] }}%)</div>
                            </div>
                        @endforeach
                    </div>
                </div>
            @endif
        </div>
    @elseif($activeTab === 'agents')
        <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-5 space-y-3">
            <h2 class="text-base font-semibold">Sports AI Agent Activity Log</h2>
            <div class="space-y-2 text-xs">
                @forelse($agentLogs as $log)
                    <div class="p-3 rounded-xl bg-slate-100/70 dark:bg-[#111b33] flex items-center justify-between gap-4">
                        <div>
                            <div class="font-semibold">{{ $log->agent_name }}</div>
                            <div class="text-slate-400">{{ $log->message }}</div>
                        </div>
                        <div class="text-right font-mono text-slate-400">
                            <span class="text-emerald-400 uppercase font-semibold">{{ $log->status }}</span>
                            <div>{{ $log->logged_at }}</div>
                        </div>
                    </div>
                @empty
                    <div class="py-6 text-center text-slate-400">No agent logs yet.</div>
                @endforelse
            </div>
        </div>
    @elseif($activeTab === 'bankroll')
        <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-5 space-y-4">
            <div class="flex flex-wrap items-center justify-between gap-3">
                <h2 class="text-base font-semibold">Virtual Paper Bankroll (Real-Money Betting Disabled)</h2>
                <div class="flex flex-wrap items-center gap-2 text-xs">
                    @if(auth()->user()?->hasRole(\App\Enums\UserRole::ADMIN, \App\Enums\UserRole::TRADER))
                        <button wire:click="settleVirtualBets" class="px-3 py-1.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-semibold">Settle Finished Results</button>
                        <input type="number" step="1" min="1" max="100" wire:model="customFixedStake" class="w-20 rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-2 py-1 font-mono">
                        <button wire:click="updateFixedStake" class="px-2.5 py-1.5 rounded-xl bg-slate-200 dark:bg-[#111b33] hover:bg-slate-300 dark:hover:bg-[#1a2747] font-semibold">Update Stake</button>
                    @endif
                    @if(auth()->user()?->hasRole(\App\Enums\UserRole::ADMIN))
                        <button wire:click="resetVirtualBankroll" class="px-3 py-1.5 rounded-xl bg-rose-600/20 text-rose-400 hover:bg-rose-600/30 font-semibold">Reset Bankroll</button>
                    @endif
                </div>
            </div>
            <div class="grid grid-cols-2 md:grid-cols-6 gap-3 text-xs">
                <div class="p-3 rounded-xl bg-slate-100/70 dark:bg-[#111b33]">Initial: <span class="font-mono font-bold">${{ number_format((float) ($bankroll->initial_balance ?? 1000), 2) }}</span></div>
                <div class="p-3 rounded-xl bg-slate-100/70 dark:bg-[#111b33]">Current: <span class="font-mono font-bold">${{ number_format((float) ($bankroll->current_balance ?? 1000), 2) }}</span></div>
                <div class="p-3 rounded-xl bg-slate-100/70 dark:bg-[#111b33]">Total Staked: <span class="font-mono font-bold">${{ number_format((float) ($bankroll->total_staked ?? 0), 2) }}</span></div>
                <div class="p-3 rounded-xl bg-slate-100/70 dark:bg-[#111b33]">Fixed Stake: <span class="font-mono font-bold">${{ number_format((float) ($bankroll->fixed_stake ?? 10), 2) }}</span></div>
                <div class="p-3 rounded-xl bg-slate-100/70 dark:bg-[#111b33]">Win Rate: <span class="font-mono font-bold">{{ number_format($winRatePct, 1) }}%</span></div>
                <div class="p-3 rounded-xl bg-slate-100/70 dark:bg-[#111b33]">Paper ROI: <span class="font-mono font-bold {{ $bankrollRoiPct >= 0 ? 'text-emerald-400' : 'text-rose-400' }}">{{ $bankrollRoiPct >= 0 ? '+' : '' }}{{ number_format($bankrollRoiPct, 2) }}%</span></div>
            </div>
            <div class="overflow-x-auto">
                <table class="w-full text-xs">
                    <thead>
                        <tr class="text-left uppercase text-slate-400 border-b border-slate-200 dark:border-[#1a2747]">
                            <th class="py-2 pr-3">Prediction</th>
                            <th class="py-2 pr-3">Stake</th>
                            <th class="py-2 pr-3">Odds</th>
                            <th class="py-2 pr-3">Status</th>
                            <th class="py-2">Net PnL</th>
                        </tr>
                    </thead>
                    <tbody class="divide-y divide-slate-200/60 dark:divide-[#1a2747]/60">
                        @forelse($virtualBets as $vb)
                            <tr>
                                <td class="py-2 pr-3 font-mono">{{ $vb->prediction_uid }}</td>
                                <td class="py-2 pr-3 font-mono">${{ number_format((float) $vb->stake, 2) }}</td>
                                <td class="py-2 pr-3 font-mono">{{ number_format((float) $vb->decimal_odds, 2) }}</td>
                                <td class="py-2 pr-3 uppercase font-semibold">{{ $vb->status }}</td>
                                <td class="py-2 font-mono">${{ number_format((float) $vb->net_pnl, 2) }}</td>
                            </tr>
                        @empty
                            <tr><td colspan="5" class="py-6 text-center text-slate-400">No virtual bets recorded yet. Use "Virtual Bet" on any prediction in Today's Predictions.</td></tr>
                        @endforelse
                    </tbody>
                </table>
            </div>
        </div>
    @elseif($activeTab === 'models')
        <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-5 space-y-3">
            <h2 class="text-base font-semibold">Champion vs. Challenger Sports Models</h2>
            <div class="space-y-3 text-xs">
                @foreach($models as $m)
                    @php $metric = $modelMetrics->get($m->code); @endphp
                    <div class="p-3 rounded-xl bg-slate-100/70 dark:bg-[#111b33] space-y-2">
                        <div class="flex items-center justify-between">
                            <div>
                                <div class="font-semibold">{{ $m->name }} <span class="font-mono text-slate-400">({{ $m->code }})</span></div>
                                <div class="text-slate-400">
                                    Sport: {{ $m->sport_code }}
                                    @if($metric)
                                        · Brier: <span class="font-mono text-slate-200">{{ number_format((float) $metric->brier_score, 4) }}</span>
                                        · LogLoss: <span class="font-mono text-slate-200">{{ number_format((float) $metric->log_loss, 4) }}</span>
                                        · Accuracy: <span class="font-mono text-emerald-400">{{ number_format((float) $metric->accuracy_pct, 1) }}%</span>
                                    @endif
                                </div>
                            </div>
                            <div class="flex items-center gap-2">
                                <span class="px-2 py-0.5 rounded uppercase font-semibold {{ $m->status === 'champion' ? 'bg-emerald-500/15 text-emerald-400' : 'bg-blue-500/15 text-blue-400' }}">{{ $m->status }}</span>
                                @if($m->status !== 'champion' && auth()->user()?->hasRole(\App\Enums\UserRole::ADMIN))
                                    <button wire:click="setChampionModel('{{ $m->code }}')" class="px-2.5 py-1 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-semibold">Promote</button>
                                @endif
                            </div>
                        </div>
                        @if($metric)
                            <div class="w-full h-1.5 rounded-full bg-slate-700/50 overflow-hidden">
                                <div class="h-full bg-emerald-500 rounded-full" style="width: {{ min(100, max(5, (float) $metric->accuracy_pct)) }}%"></div>
                            </div>
                        @endif
                    </div>
                @endforeach
            </div>
        </div>
    @elseif($activeTab === 'providers' || $activeTab === 'settings')
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-5 space-y-4">
                <h2 class="text-base font-semibold">Sports Data &amp; Odds Providers</h2>
                <div class="space-y-2 text-xs">
                    @foreach($providers as $prov)
                        <div class="p-3 rounded-xl bg-slate-100/70 dark:bg-[#111b33] flex items-center justify-between">
                            <div>
                                <div class="font-semibold">{{ $prov->name }} ({{ strtoupper($prov->tier) }})</div>
                                <div class="text-slate-400">Rate limit: {{ $prov->rate_limit_per_min }} req/min</div>
                            </div>
                            <span class="px-2 py-0.5 rounded uppercase font-semibold {{ $prov->status === 'ready' || $prov->status === 'configured' ? 'bg-emerald-500/15 text-emerald-400' : 'bg-amber-500/15 text-amber-400' }}">{{ $prov->status }}</span>
                        </div>
                    @endforeach
                </div>
                @if(auth()->user()?->hasRole(\App\Enums\UserRole::ADMIN))
                    <form wire:submit="saveProviderKeys" class="space-y-3 pt-2">
                        <input type="password" wire:model="sportsDataApiKey" placeholder="football-data.org / API-Football Key" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-3 py-2 text-xs font-mono">
                        <input type="password" wire:model="sportsOddsApiKey" placeholder="The Odds API Key" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-3 py-2 text-xs font-mono">
                        <button type="submit" class="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold">Save Encrypted Provider Keys</button>
                    </form>
                @endif
            </div>
            <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-5 space-y-3">
                <h2 class="text-base font-semibold">Supported Football Competitions &amp; Responsible Policy</h2>
                <p class="text-xs text-slate-400">No prediction is guaranteed or risk-free. Real-money betting is strictly disabled.</p>
                <div class="max-h-64 overflow-y-auto space-y-1.5 text-xs">
                    @foreach($competitions as $comp)
                        <div class="p-2 rounded-lg bg-slate-100/70 dark:bg-[#111b33] flex items-center justify-between">
                            <span>{{ $comp->name }} <span class="text-slate-400">({{ $comp->country }})</span></span>
                            @if(auth()->user()?->hasRole(\App\Enums\UserRole::ADMIN, \App\Enums\UserRole::TRADER))
                                <button wire:click="toggleCompetition('{{ $comp->code }}')" class="px-2 py-0.5 rounded font-semibold {{ $comp->is_enabled ? 'bg-emerald-500/15 text-emerald-400' : 'bg-slate-500/15 text-slate-400' }}">
                                    {{ $comp->is_enabled ? 'Enabled' : 'Disabled' }}
                                </button>
                            @endif
                        </div>
                    @endforeach
                </div>
            </div>
        </div>
    @else
        <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div class="lg:col-span-2 rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-5 space-y-4">
                <div class="flex flex-wrap items-center justify-between gap-3">
                    <div>
                        <h2 class="text-base font-semibold">
                            {{ $activeTab === 'predictions' ? "Today's Predictions ({$kigaliToday} Africa/Kigali)" : 'Published Analytical Predictions' }}
                            ({{ ($activeTab === 'predictions' ? $todaysPredictions : $predictions)->count() }})
                        </h2>
                        <p class="text-xs text-slate-400">Calibrated statistical probabilities &amp; fair odds (bookmaker odds shown only when live feed is connected)</p>
                    </div>
                    <div class="flex items-center gap-2">
                        <select wire:model="comboLegs" class="rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-2.5 py-1.5 text-xs">
                            <option value="2">2-Leg Combo</option>
                            <option value="3">3-Leg Combo</option>
                        </select>
                        <button wire:click="suggestComboPredictions" class="px-3 py-1.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold">Auto-Suggest Combo</button>
                    </div>
                </div>

                @if(!empty($suggestedCombo))
                    <div class="rounded-xl border border-blue-500/30 bg-blue-500/10 p-4 space-y-2 text-xs">
                        <div class="flex flex-wrap items-center justify-between gap-2">
                            <span class="font-semibold text-blue-300">Suggested Educational Combo ({{ count($suggestedCombo['legs']) }} Independent Matches)</span>
                            <span class="font-mono font-bold text-emerald-400">Combined Fair Odds: {{ $suggestedCombo['combined_odds'] }} · Joint Prob: {{ $suggestedCombo['joint_prob_pct'] }}%</span>
                        </div>
                        <div class="grid grid-cols-1 md:grid-cols-3 gap-2">
                            @foreach($suggestedCombo['legs'] as $leg)
                                <div class="p-2.5 rounded-lg bg-white/80 dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
                                    <div class="font-semibold">{{ $leg['fixture'] }}</div>
                                    <div class="text-slate-400">{{ $leg['competition'] }} · {{ strtoupper($leg['market']) }}: <span class="text-blue-400 font-semibold">{{ $leg['outcome'] }}</span></div>
                                    <div class="font-mono mt-0.5">Prob: {{ $leg['probability'] }}% · Odds: {{ $leg['odds'] }} · Q: {{ $leg['quality'] }}/100</div>
                                </div>
                            @endforeach
                        </div>
                        <div class="text-[11px] text-amber-300">Loss probability: {{ $suggestedCombo['loss_prob_pct'] }}% · Virtual payout (${{ number_format($accStake, 0) }} stake): ${{ number_format($suggestedCombo['virtual_payout'], 2) }}. Combos carry lower win probability than singles and are not guaranteed.</div>
                    </div>
                @endif

                @php $displayList = $activeTab === 'predictions' ? $todaysPredictions : $predictions; @endphp
                @if($displayList->isEmpty())
                    <div class="py-8 text-center text-sm text-slate-400">No qualifying predictions published for this filter yet.</div>
                @else
                    <div class="overflow-x-auto">
                        <table class="w-full text-xs">
                            <thead>
                                <tr class="text-left uppercase text-slate-400 border-b border-slate-200 dark:border-[#1a2747]">
                                    <th class="py-2 pr-3">Fixture</th>
                                    <th class="py-2 pr-3">Market</th>
                                    <th class="py-2 pr-3">Prob</th>
                                    <th class="py-2 pr-3">Fair / Book</th>
                                    <th class="py-2 pr-3">Quality</th>
                                    <th class="py-2 text-right">Virtual Sim</th>
                                </tr>
                            </thead>
                            <tbody class="divide-y divide-slate-200/60 dark:divide-[#1a2747]/60">
                                @foreach($displayList as $p)
                                    <tr>
                                        <td class="py-2 pr-3 font-medium">
                                            <a href="{{ route('dashboard.sports.match', ['fixtureUid' => $p->fixture_uid]) }}" wire:navigate class="text-blue-400 hover:underline">
                                                {{ $p->home_team ? "{$p->home_team} vs {$p->away_team}" : $p->fixture_uid }}
                                            </a>
                                            <div class="text-[10px] text-slate-400">{{ $p->competition_code }} · {{ $p->kickoff_utc ?? '' }}</div>
                                        </td>
                                        <td class="py-2 pr-3">{{ strtoupper($p->market_code) }}: {{ $p->predicted_outcome }}</td>
                                        <td class="py-2 pr-3 font-mono">{{ number_format((float) $p->model_probability * 100, 1) }}%</td>
                                        <td class="py-2 pr-3 font-mono">{{ number_format((float) $p->fair_odds, 2) }} / {{ $p->bookmaker_odds ?? '—' }}</td>
                                        <td class="py-2 pr-3 font-mono">{{ number_format((float) $p->quality_score, 0) }}/100</td>
                                        <td class="py-2 text-right">
                                            @if(auth()->user()?->hasRole(\App\Enums\UserRole::ADMIN, \App\Enums\UserRole::TRADER))
                                                <button wire:click="placeVirtualBet('{{ $p->prediction_uid }}')" class="px-2 py-1 rounded-lg bg-slate-200 dark:bg-[#111b33] hover:bg-blue-600 hover:text-white text-[11px] font-medium">
                                                    Virtual Bet
                                                </button>
                                            @endif
                                        </td>
                                    </tr>
                                @endforeach
                            </tbody>
                        </table>
                    </div>
                @endif
            </div>

            <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-5">
                <h2 class="text-base font-semibold mb-3">AI Agent Activity</h2>
                <div class="space-y-2 text-xs">
                    @forelse($agentLogs as $log)
                        <div class="p-2.5 rounded-xl bg-slate-100/70 dark:bg-[#111b33]">
                            <div class="flex justify-between font-semibold">
                                <span>{{ $log->agent_name }}</span>
                                <span class="text-emerald-400 uppercase">{{ $log->status }}</span>
                            </div>
                            <div class="text-slate-400 mt-0.5">{{ $log->message }}</div>
                        </div>
                    @empty
                        <div class="text-slate-400 py-4">Awaiting first worker cycle heartbeat.</div>
                    @endforelse
                </div>
            </div>
        </div>
    @endif
</div>
