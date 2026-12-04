<div class="space-y-6" wire:poll.5s>
    <div class="flex flex-wrap items-center justify-between gap-4">
        <div>
            <h1 class="text-xl font-semibold tracking-tight">Risk Management Center</h1>
            <p class="text-xs text-slate-400 mt-0.5">Circuit breakers, position sizing limits &amp; emergency kill-switch ({{ strtoupper($tradingMode) }})</p>
        </div>
        <button wire:click="toggleEmergencyStop"
                wire:confirm="{{ ($riskSettings->emergency_stop_active ?? false) ? 'Clear Emergency Stop and allow new entries?' : 'Activate Emergency Stop and halt all new trades?' }}"
                class="px-4 py-2 rounded-lg font-semibold text-xs uppercase tracking-wider {{ ($riskSettings->emergency_stop_active ?? false) ? 'bg-emerald-600 hover:bg-emerald-500 text-white' : 'bg-rose-600 hover:bg-rose-500 text-white' }}">
            {{ ($riskSettings->emergency_stop_active ?? false) ? 'Clear Emergency Stop' : 'EMERGENCY STOP' }}
        </button>
    </div>

    @if ($statusMessage)
        <div class="p-3 rounded-lg text-xs {{ $statusError ? 'bg-rose-500/15 border border-rose-500/30 text-rose-400' : 'bg-emerald-500/15 border border-emerald-500/30 text-emerald-400' }}">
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

    @if ($riskSettings)
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
                <div class="text-xs text-slate-400">Risk / Trade</div>
                <div class="text-xl font-bold font-mono mt-1">{{ $riskSettings->risk_per_trade_pct }}%</div>
                <div class="text-[11px] text-slate-400 mt-1">Max Asset Alloc: {{ $riskSettings->max_asset_allocation_pct }}%</div>
            </div>
            <div class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
                <div class="text-xs text-slate-400">Daily / Weekly Loss Limit</div>
                <div class="text-xl font-bold font-mono mt-1">{{ $riskSettings->max_daily_loss_pct }}% / {{ $riskSettings->max_weekly_loss_pct }}%</div>
                <div class="text-[11px] font-mono mt-1 {{ $dailyPnl >= 0 ? 'text-emerald-400' : 'text-rose-400' }}">
                    Today: {{ $dailyPnl >= 0 ? '+' : '' }}${{ number_format($dailyPnl, 2) }} • 7d: {{ $weeklyPnl >= 0 ? '+' : '' }}${{ number_format($weeklyPnl, 2) }}
                </div>
            </div>
            <div class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
                <div class="text-xs text-slate-400">Max Drawdown / Loss Streak</div>
                <div class="text-xl font-bold font-mono mt-1 text-rose-400">{{ $riskSettings->max_portfolio_drawdown_pct }}%</div>
                <div class="text-[11px] text-slate-400 font-mono mt-1">Streak: {{ $consecLosses }} / {{ $riskSettings->consecutive_loss_limit }} ({{ $riskSettings->cooldown_minutes }}m cooldown)</div>
            </div>
            <div class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
                <div class="text-xs text-slate-400">Open Slots / Min R:R</div>
                <div class="text-xl font-bold font-mono mt-1">{{ $openPositionsCount }} / {{ $riskSettings->max_simultaneous_positions }}</div>
                <div class="text-[11px] text-slate-400 font-mono mt-1">Min R:R {{ $riskSettings->min_reward_to_risk_ratio }}:1</div>
            </div>
        </div>

        <!-- Edit Risk Policy -->
        <form wire:submit="saveRiskPolicy" class="p-5 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747] space-y-4">
            <div class="flex items-center justify-between">
                <h2 class="text-sm font-semibold">Edit Risk Policy Parameters</h2>
                <button type="submit" wire:loading.attr="disabled" wire:target="saveRiskPolicy"
                        class="px-4 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-60 text-white text-xs font-semibold">
                    <span wire:loading.remove wire:target="saveRiskPolicy">Save Policy</span>
                    <span wire:loading wire:target="saveRiskPolicy">Saving...</span>
                </button>
            </div>
            <div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3 text-xs">
                <div>
                    <label class="block text-slate-400 mb-1">Risk / Trade (%)</label>
                    <input type="text" wire:model="riskPerTradePct" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-2.5 py-1.5 font-mono">
                </div>
                <div>
                    <label class="block text-slate-400 mb-1">Max Daily Loss (%)</label>
                    <input type="text" wire:model="maxDailyLossPct" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-2.5 py-1.5 font-mono">
                </div>
                <div>
                    <label class="block text-slate-400 mb-1">Max Weekly Loss (%)</label>
                    <input type="text" wire:model="maxWeeklyLossPct" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-2.5 py-1.5 font-mono">
                </div>
                <div>
                    <label class="block text-slate-400 mb-1">Max Drawdown (%)</label>
                    <input type="text" wire:model="maxPortfolioDrawdownPct" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-2.5 py-1.5 font-mono">
                </div>
                <div>
                    <label class="block text-slate-400 mb-1">Max Open Positions</label>
                    <input type="number" wire:model="maxSimultaneousPositions" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-2.5 py-1.5 font-mono">
                </div>
                <div>
                    <label class="block text-slate-400 mb-1">Max Asset Alloc (%)</label>
                    <input type="text" wire:model="maxAssetAllocationPct" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-2.5 py-1.5 font-mono">
                </div>
                <div>
                    <label class="block text-slate-400 mb-1">Min R:R Ratio</label>
                    <input type="text" wire:model="minRewardToRiskRatio" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-2.5 py-1.5 font-mono">
                </div>
                <div>
                    <label class="block text-slate-400 mb-1">Consec. Loss Limit</label>
                    <input type="number" wire:model="consecutiveLossLimit" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-2.5 py-1.5 font-mono">
                </div>
                <div>
                    <label class="block text-slate-400 mb-1">Cooldown (min)</label>
                    <input type="number" wire:model="cooldownMinutes" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-2.5 py-1.5 font-mono">
                </div>
            </div>
        </form>
    @endif

    <div class="p-5 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
        <h2 class="text-sm font-semibold mb-3">Risk Events Log ({{ strtoupper($tradingMode) }})</h2>
        @if ($riskEvents->isEmpty())
            <p class="text-xs text-slate-400">No risk events recorded in {{ strtoupper($tradingMode) }} mode.</p>
        @else
            <div class="space-y-2 text-xs">
                @foreach ($riskEvents as $event)
                    @php
                        $sevBadge = match ($event->severity) {
                            'critical' => 'bg-rose-500/15 text-rose-400 border-rose-500/30',
                            'warning' => 'bg-amber-500/15 text-amber-400 border-amber-500/30',
                            default => 'bg-blue-500/15 text-blue-400 border-blue-500/30',
                        };
                    @endphp
                    <div class="p-2.5 rounded-lg bg-slate-100 dark:bg-[#111b33] flex flex-wrap items-center justify-between gap-2">
                        <div class="flex items-center gap-2">
                            <span class="px-2 py-0.5 rounded text-[10px] font-bold uppercase border {{ $sevBadge }}">
                                {{ $event->severity }}
                            </span>
                            <span>{{ $event->message }}</span>
                        </div>
                        <span class="font-mono text-slate-400">{{ $event->occurred_at }}</span>
                    </div>
                @endforeach
            </div>
        @endif
    </div>
</div>
