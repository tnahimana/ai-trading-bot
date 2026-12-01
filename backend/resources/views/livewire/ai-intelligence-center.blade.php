<div class="space-y-6">
    <h1 class="text-xl font-semibold tracking-tight">AI Intelligence Center</h1>

    <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div class="p-5 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
            <h2 class="text-sm font-semibold mb-3">Registered ML Models</h2>
            @if ($models->isEmpty())
                <p class="text-xs text-slate-400">No models registered yet. ML training pipeline is scheduled in Phase 6.</p>
            @else
                <ul class="space-y-2 text-xs">
                    @foreach ($models as $model)
                        <li class="flex justify-between p-2 rounded bg-slate-100 dark:bg-[#111b33]">
                            <span>{{ $model->name }} ({{ $model->algorithm }})</span>
                            <span class="uppercase font-semibold text-blue-400">{{ $model->status }}</span>
                        </li>
                    @endforeach
                </ul>
            @endif
        </div>

        <div class="p-5 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
            <h2 class="text-sm font-semibold mb-3">AI Decision Explanations</h2>
            @if ($explanations->isEmpty())
                <p class="text-xs text-slate-400">No AI decision explanations logged yet.</p>
            @else
                <div class="space-y-2 text-xs">
                    @foreach ($explanations as $exp)
                        <div class="p-2.5 rounded bg-slate-100 dark:bg-[#111b33]">
                            <div class="font-semibold">{{ $exp->symbol }} — {{ $exp->signal }}</div>
                            <div class="text-slate-400 mt-1">{{ $exp->explanation }}</div>
                        </div>
                    @endforeach
                </div>
            @endif
        </div>
    </div>
</div>
