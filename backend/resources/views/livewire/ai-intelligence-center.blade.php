<div class="space-y-6" wire:poll.10s>
    <div>
        <h1 class="text-xl font-semibold tracking-tight">AI Intelligence Center</h1>
        <p class="text-xs text-slate-400 mt-0.5">Model registry, chronological out-of-sample evaluation, live market regimes &amp; decision rationales</p>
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
                            str_contains($rName, 'volatile') => 'bg-amber-500/15 text-amber-400 border-amber-500/30',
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
        <h2 class="text-sm font-semibold mb-3">AI Decision Explanations</h2>
        @if ($explanations->isEmpty())
            <p class="text-xs text-slate-400">No AI decision explanations logged yet.</p>
        @else
            <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                @foreach ($explanations as $exp)
                    <div class="p-3 rounded-xl bg-slate-100 dark:bg-[#111b33] border border-slate-200 dark:border-[#1a2747]">
                        <div class="flex items-center justify-between">
                            <span class="font-semibold text-blue-400">{{ $exp->symbol }} — {{ $exp->signal }}</span>
                            <span class="font-mono text-slate-400">Conf {{ number_format((float) $exp->confidence * 100, 1) }}%</span>
                        </div>
                        <div class="text-slate-500 dark:text-slate-400 mt-1.5 leading-relaxed">{{ $exp->explanation }}</div>
                    </div>
                @endforeach
            </div>
        @endif
    </div>
</div>
