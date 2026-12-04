<div class="space-y-6">
    <h1 class="text-xl font-semibold tracking-tight">Backtesting Laboratory</h1>

    @if ($statusMessage)
        <div class="p-3 rounded-lg text-xs {{ $statusError ? 'bg-rose-500/15 border border-rose-500/30 text-rose-400' : 'bg-blue-500/15 border border-blue-500/30 text-blue-300' }}">
            {{ $statusMessage }}
        </div>
    @endif

    <form wire:submit="launchBacktest" class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747] grid grid-cols-1 md:grid-cols-7 gap-3 items-end">
        <div>
            <label class="block text-xs text-slate-400 mb-1">Strategy</label>
            <select wire:model="strategyId" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-2.5 py-1.5 text-xs">
                @foreach ($strategies as $s)
                    <option value="{{ $s->id }}">{{ $s->name }}</option>
                @endforeach
            </select>
        </div>
        <div>
            <label class="block text-xs text-slate-400 mb-1">Pair</label>
            <select wire:model="pairId" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-2.5 py-1.5 text-xs">
                @foreach ($pairs as $p)
                    <option value="{{ $p->id }}">{{ $p->symbol }}</option>
                @endforeach
            </select>
        </div>
        <div>
            <label class="block text-xs text-slate-400 mb-1">Timeframe</label>
            <select wire:model="timeframe" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-2.5 py-1.5 text-xs">
                @foreach (['15m', '1h'] as $tf)
                    <option value="{{ $tf }}">{{ $tf }}</option>
                @endforeach
            </select>
        </div>
        <div>
            <label class="block text-xs text-slate-400 mb-1">Lookback</label>
            <select wire:model="lookbackCandles" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-2.5 py-1.5 text-xs font-mono">
                <option value="250">250 bars</option>
                <option value="500">500 bars</option>
                <option value="1000">1,000 bars</option>
                <option value="2000">2,000 bars</option>
            </select>
        </div>
        <div>
            <label class="block text-xs text-slate-400 mb-1">Capital (USDT)</label>
            <input type="text" wire:model="initialCapital" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-2.5 py-1.5 text-xs font-mono">
        </div>
        <div>
            <label class="block text-xs text-slate-400 mb-1">Slippage (bps)</label>
            <input type="text" wire:model="slippageBps" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-2.5 py-1.5 text-xs font-mono">
        </div>
        <button type="submit" wire:loading.attr="disabled" wire:target="launchBacktest"
                class="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-60 text-white text-xs font-semibold">
            <span wire:loading.remove wire:target="launchBacktest">Run Backtest</span>
            <span wire:loading wire:target="launchBacktest">Running...</span>
        </button>
    </form>

    <!-- Short-Term Trade Settings for Post-Backtest Execution -->
    <div class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747] flex flex-wrap items-end gap-4">
        <div>
            <div class="text-xs font-semibold text-slate-800 dark:text-slate-200">Short-Term Trade Settings</div>
            <div class="text-[11px] text-slate-400">Configure duration &amp; risk targets before launching from a backtest row below</div>
        </div>
        <div>
            <label class="block text-xs text-slate-400 mb-1">Duration</label>
            <select wire:model="shortDurationMinutes" class="rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-2.5 py-1.5 text-xs">
                <option value="15">15 Minutes</option>
                <option value="60">1 Hour</option>
                <option value="240">4 Hours</option>
            </select>
        </div>
        <div class="w-24">
            <label class="block text-xs text-slate-400 mb-1">SL %</label>
            <input type="text" wire:model="shortSlPct" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-2.5 py-1.5 text-xs font-mono">
        </div>
        <div class="w-24">
            <label class="block text-xs text-slate-400 mb-1">TP %</label>
            <input type="text" wire:model="shortTpPct" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-2.5 py-1.5 text-xs font-mono">
        </div>
    </div>

    <div class="p-5 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747] overflow-x-auto" wire:poll.10s>
        @if ($runs->isEmpty())
            <p class="text-sm text-slate-400">No backtest runs executed yet. Select a strategy and pair above to run a realistic backtest.</p>
        @else
            <table class="w-full text-xs text-left min-w-[820px]">
                <thead class="text-slate-400 border-b border-slate-200 dark:border-[#1a2747]">
                    <tr>
                        <th class="py-2 pr-3">Strategy</th>
                        <th class="py-2 pr-3">Pair</th>
                        <th class="py-2 pr-3">TF</th>
                        <th class="py-2 pr-3">Trades</th>
                        <th class="py-2 pr-3">Net PnL</th>
                        <th class="py-2 pr-3">ROI</th>
                        <th class="py-2 pr-3">PF</th>
                        <th class="py-2 pr-3">Sharpe</th>
                        <th class="py-2 pr-3">Max DD</th>
                        <th class="py-2 pr-3">Validated</th>
                        <th class="py-2 text-right">Action</th>
                    </tr>
                </thead>
                <tbody class="divide-y divide-slate-200 dark:divide-[#1a2747]">
                    @foreach ($runs as $run)
                        <tr>
                            <td class="py-2 pr-3 font-medium">{{ $run->strategy_name }}</td>
                            <td class="py-2 pr-3">{{ $run->symbol }}</td>
                            <td class="py-2 pr-3 font-mono">{{ $run->timeframe }}</td>
                            <td class="py-2 pr-3 font-mono tabular-nums">{{ $run->total_trades ?? 0 }}</td>
                            <td class="py-2 pr-3 font-mono tabular-nums {{ (float) ($run->net_profit ?? 0) >= 0 ? 'text-emerald-400' : 'text-rose-400' }}">
                                ${{ number_format((float) ($run->net_profit ?? 0), 2) }}
                            </td>
                            <td class="py-2 pr-3 font-mono tabular-nums {{ (float) ($run->roi_pct ?? 0) >= 0 ? 'text-emerald-400' : 'text-rose-400' }}">
                                {{ number_format((float) ($run->roi_pct ?? 0), 2) }}%
                            </td>
                            <td class="py-2 pr-3 font-mono tabular-nums">{{ number_format((float) ($run->profit_factor ?? 0), 2) }}</td>
                            <td class="py-2 pr-3 font-mono tabular-nums">{{ $run->sharpe_ratio ?? '-' }}</td>
                            <td class="py-2 pr-3 font-mono tabular-nums">{{ $run->max_drawdown_pct ?? '-' }}%</td>
                            <td class="py-2 pr-3">
                                <span class="px-2 py-0.5 rounded {{ $run->passed_validation ? 'bg-emerald-500/20 text-emerald-400' : 'bg-rose-500/20 text-rose-400' }}">
                                    {{ $run->passed_validation ? 'Passed' : 'Rejected' }}
                                </span>
                            </td>
                            <td class="py-2 text-right">
                                <button wire:click="createShortTermTrade({{ $run->id }})"
                                        wire:confirm="Create a risk-gated short-term trade for {{ $run->symbol }}?"
                                        wire:loading.attr="disabled"
                                        class="px-2.5 py-1 rounded bg-emerald-600 hover:bg-emerald-500 disabled:opacity-60 text-white text-[11px] font-semibold">
                                    Short-Term Trade
                                </button>
                            </td>
                        </tr>
                    @endforeach
                </tbody>
            </table>
        @endif
    </div>
</div>
