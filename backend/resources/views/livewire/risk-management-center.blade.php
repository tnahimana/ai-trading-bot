<div class="space-y-6" wire:poll.5s>
    <div class="flex items-center justify-between">
        <h1 class="text-xl font-semibold tracking-tight">Risk Management Center</h1>
        <button wire:click="toggleEmergencyStop"
                class="px-4 py-2 rounded-lg font-semibold text-xs uppercase tracking-wider {{ ($riskSettings->emergency_stop_active ?? false) ? 'bg-emerald-600 hover:bg-emerald-500 text-white' : 'bg-rose-600 hover:bg-rose-500 text-white' }}">
            {{ ($riskSettings->emergency_stop_active ?? false) ? 'Clear Emergency Stop' : 'EMERGENCY STOP' }}
        </button>
    </div>

    @if ($riskSettings)
        <div class="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
                <div class="text-xs text-slate-400">Risk / Trade</div>
                <div class="text-xl font-bold font-mono mt-1">{{ $riskSettings->risk_per_trade_pct }}%</div>
            </div>
            <div class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
                <div class="text-xs text-slate-400">Max Daily / Weekly Loss</div>
                <div class="text-xl font-bold font-mono mt-1">{{ $riskSettings->max_daily_loss_pct }}% / {{ $riskSettings->max_weekly_loss_pct }}%</div>
            </div>
            <div class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
                <div class="text-xs text-slate-400">Max Drawdown</div>
                <div class="text-xl font-bold font-mono mt-1 text-rose-400">{{ $riskSettings->max_portfolio_drawdown_pct }}%</div>
            </div>
            <div class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
                <div class="text-xs text-slate-400">Max Positions / R:R</div>
                <div class="text-xl font-bold font-mono mt-1">{{ $riskSettings->max_simultaneous_positions }} / {{ $riskSettings->min_reward_to_risk_ratio }}:1</div>
            </div>
        </div>
    @endif

    <div class="p-5 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
        <h2 class="text-sm font-semibold mb-3">Risk Events Log</h2>
        @if ($riskEvents->isEmpty())
            <p class="text-xs text-slate-400">No risk events recorded.</p>
        @else
            <div class="space-y-2 text-xs">
                @foreach ($riskEvents as $event)
                    <div class="p-2.5 rounded bg-slate-100 dark:bg-[#111b33] flex justify-between">
                        <span><strong class="uppercase">[{{ $event->severity }}]</strong> {{ $event->message }}</span>
                        <span class="font-mono text-slate-400">{{ $event->occurred_at }}</span>
                    </div>
                @endforeach
            </div>
        @endif
    </div>
</div>
