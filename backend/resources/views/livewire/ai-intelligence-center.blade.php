<div class="space-y-6" wire:poll.10s>
    <div>
        <h1 class="text-xl font-semibold tracking-tight">AI Intelligence Center</h1>
        <p class="text-xs text-slate-400 mt-0.5">Model registry, chronological OOS evaluation, loss diagnostics, capital protection &amp; decision transparency</p>
    </div>

    <!-- Live Market Regimes -->
    <div class="p-5 rounded-2xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
        <h2 class="text-sm font-semibold mb-3">Live Market Regimes (1h)</h2>
        @if ($regimes->isEmpty())
            <p class="text-xs text-slate-400">No active pairs configured.</p>
        @else
            <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 text-xs">
                @foreach ($regimes as $reg)
                    @php
                        $rName = $reg->regime ?? 'pending';
                        $rColor = match (true) {
                            str_contains($rName, 'bull') => 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
                            str_contains($rName, 'bear') => 'bg-rose-500/15 text-rose-400 border-rose-500/30',
                            str_contains($rName, 'volatile') || str_contains($rName, 'volatility') => 'bg-amber-500/15 text-amber-400 border-amber-500/30',
                            default => 'bg-blue-500/15 text-blue-400 border-blue-500/30',
                        };
                    @endphp
                    <div class="p-3 rounded-xl bg-slate-100 dark:bg-[#111b33] border border-slate-200 dark:border-[#1a2747] space-y-1.5">
                        <div class="flex items-center justify-between">
                            <span class="font-semibold text-slate-900 dark:text-slate-100">{{ $reg->symbol }}</span>
                            <span class="px-2 py-0.5 rounded text-[10px] font-semibold uppercase border {{ $rColor }}">
                                {{ str_replace('_', ' ', $rName) }}
                            </span>
                        </div>
                        <div class="font-mono text-[11px] text-slate-400 flex justify-between">
                            <span>Conf: {{ $reg->confidence !== null ? number_format((float) $reg->confidence * 100, 0) . '%' : '-' }}</span>
                            <span>Vol: {{ $reg->volatility_score !== null ? number_format((float) $reg->volatility_score, 2) : '-' }}</span>
                        </div>
                    </div>
                @endforeach
            </div>
        @endif
    </div>

    <!-- Capital Protection Summary -->
    @if ($risk)
        <div class="grid grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
            <div class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
                <div class="text-slate-400">Risk / Trade</div>
                <div class="text-lg font-bold font-mono mt-1">{{ $risk->risk_per_trade_pct }}%</div>
            </div>
            <div class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
                <div class="text-slate-400">Portfolio Exposure</div>
                <div class="text-lg font-bold font-mono mt-1">{{ number_format($exposurePct, 1) }}%</div>
            </div>
            <div class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
                <div class="text-slate-400">Daily / Weekly PnL</div>
                <div class="text-lg font-bold font-mono mt-1 {{ $dailyPnl >= 0 ? 'text-emerald-400' : 'text-rose-400' }}">
                    ${{ number_format($dailyPnl, 2) }} / ${{ number_format($weeklyPnl, 2) }}
                </div>
            </div>
            <div class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
                <div class="text-slate-400">Kill-Switch Status</div>
                <div class="text-lg font-bold font-mono mt-1 {{ $risk->emergency_stop_active ? 'text-rose-400' : 'text-emerald-400' }}">
                    {{ $risk->emergency_stop_active ? 'HALTED' : 'ARMED' }}
                </div>
            </div>
        </div>
    @endif

    <!-- Loss Analysis Center -->
    <div class="grid grid-cols-1 lg:grid-cols-3 gap-4 text-xs">
        <div class="p-5 rounded-2xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
            <h2 class="text-sm font-semibold mb-3">Losses by Asset ({{ strtoupper($tradingMode) }})</h2>
            @forelse ($lossesBySymbol as $row)
                <div class="flex justify-between py-1.5 border-b border-slate-200/60 dark:border-[#1a2747]/60 font-mono">
                    <span class="font-sans font-medium">{{ $row->symbol }} ({{ $row->loss_count }})</span>
                    <span class="text-rose-400">${{ number_format((float) $row->total_loss, 2) }} <span class="text-slate-400">(fee ${{ number_format((float) $row->total_fees, 2) }})</span></span>
                </div>
            @empty
                <p class="text-slate-400">No losing trades recorded.</p>
            @endforelse
        </div>

        <div class="p-5 rounded-2xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
            <h2 class="text-sm font-semibold mb-3">Losses by Strategy</h2>
            @forelse ($lossesByStrategy as $row)
                <div class="flex justify-between py-1.5 border-b border-slate-200/60 dark:border-[#1a2747]/60 font-mono">
                    <span class="font-sans font-medium">{{ $row->strategy_name }} ({{ $row->loss_count }})</span>
                    <span class="text-rose-400">${{ number_format((float) $row->total_loss, 2) }}</span>
                </div>
            @empty
                <p class="text-slate-400">No losing trades recorded.</p>
            @endforelse
        </div>

        <div class="p-5 rounded-2xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
            <h2 class="text-sm font-semibold mb-3">Losses by Exit Reason</h2>
            @forelse ($lossesByReason as $row)
                <div class="flex justify-between py-1.5 border-b border-slate-200/60 dark:border-[#1a2747]/60 font-mono">
                    <span class="font-sans font-medium">{{ str_replace('_', ' ', $row->exit_reason) }} ({{ $row->loss_count }})</span>
                    <span class="text-rose-400">${{ number_format((float) $row->total_loss, 2) }}</span>
                </div>
            @empty
                <p class="text-slate-400">No losing trades recorded.</p>
            @endforelse
        </div>
    </div>

    <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div class="p-5 rounded-2xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
            <h2 class="text-sm font-semibold mb-3">Registered ML Models</h2>
            @if ($models->isEmpty())
                <p class="text-xs text-slate-400">No models registered yet.</p>
            @else
                <div class="space-y-2 text-xs">
                    @foreach ($models as $model)
                        @php
                            $mBadge = match ($model->status) {
                                'champion' => 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
                                'shadow' => 'bg-blue-500/15 text-blue-400 border-blue-500/30',
                                default => 'bg-slate-500/15 text-slate-400 border-slate-500/30',
                            };
                        @endphp
                        <div class="flex items-center justify-between p-3 rounded-xl bg-slate-100 dark:bg-[#111b33] border border-slate-200 dark:border-[#1a2747]">
                            <div>
                                <div class="font-semibold text-slate-900 dark:text-slate-100">{{ $model->name }}</div>
                                <div class="text-[11px] text-slate-400 mt-0.5">{{ $model->algorithm }} — {{ $model->target_definition }}</div>
                            </div>
                            <span class="px-2.5 py-0.5 rounded-full uppercase text-[10px] font-bold border {{ $mBadge }}">
                                {{ $model->status }}
                            </span>
                        </div>
                    @endforeach
                </div>
            @endif
        </div>

        <div class="p-5 rounded-2xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
            <h2 class="text-sm font-semibold mb-3">Training &amp; Calibration Runs (OOS)</h2>
            @if ($trainingRuns->isEmpty())
                <p class="text-xs text-slate-400">No training runs recorded yet.</p>
            @else
                <div class="space-y-2 text-xs">
                    @foreach ($trainingRuns as $run)
                        @php
                            $rBadge = match ($run->status) {
                                'completed' => 'bg-emerald-500/15 text-emerald-400',
                                'failed' => 'bg-rose-500/15 text-rose-400',
                                default => 'bg-amber-500/15 text-amber-400',
                            };
                        @endphp
                        <div class="flex items-center justify-between p-3 rounded-xl bg-slate-100 dark:bg-[#111b33] border border-slate-200 dark:border-[#1a2747]">
                            <div>
                                <div class="font-semibold text-slate-900 dark:text-slate-100">{{ $run->model_name }}</div>
                                <div class="font-mono text-[11px] text-slate-400 mt-0.5">
                                    ROC-AUC: {{ number_format((float) ($run->oos_roc_auc ?? 0), 4) }} | Brier: {{ number_format((float) ($run->brier_score ?? 0), 4) }}
                                </div>
                            </div>
                            <span class="px-2 py-0.5 rounded text-[10px] uppercase font-semibold {{ $rBadge }}">
                                {{ $run->status }}
                            </span>
                        </div>
                    @endforeach
                </div>
            @endif
        </div>
    </div>

    <div class="p-5 rounded-2xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
        <h2 class="text-sm font-semibold mb-3">AI Decision Transparency</h2>
        @if ($explanations->isEmpty())
            <p class="text-xs text-slate-400">No AI decision explanations logged yet.</p>
        @else
            <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                @foreach ($explanations as $exp)
                    @php
                        $ind = json_decode($exp->technical_indicators ?? '{}', true);
                        $ind = is_array($ind) ? $ind : [];
                    @endphp
                    <div class="p-3 rounded-xl bg-slate-100 dark:bg-[#111b33] border border-slate-200 dark:border-[#1a2747] space-y-1.5">
                        <div class="flex flex-wrap items-center justify-between gap-2">
                            <span class="font-semibold text-blue-400">{{ $exp->symbol }} — {{ $exp->signal }} ({{ $exp->strategy_name ?? 'Strategy' }})</span>
                            <span class="font-mono text-slate-400">
                                Conf {{ number_format((float) $exp->confidence * 100, 1) }}%
                                @if (isset($ind['signal_quality']))
                                    • Q {{ $ind['signal_quality'] }}/100
                                @endif
                            </span>
                        </div>
                        <div class="font-mono text-[11px] text-slate-400 flex flex-wrap gap-x-3">
                            <span>Regime: {{ str_replace('_', ' ', $exp->market_regime ?? '-') }}</span>
                            <span>Exp Net: {{ number_format((float) ($exp->expected_net_return ?? 0) * 100, 2) }}%</span>
                            <span>Status: {{ strtoupper($exp->status ?? 'executed') }}</span>
                        </div>
                        <div class="text-slate-500 dark:text-slate-400 leading-relaxed">{{ $exp->explanation }}</div>
                    </div>
                @endforeach
            </div>
        @endif
    </div>
</div>
