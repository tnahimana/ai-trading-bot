<div wire:poll.10s class="space-y-6">
    <div class="flex items-center justify-between">
        <div>
            <h1 class="text-2xl font-bold tracking-tight">Football Match Intelligence</h1>
            <p class="text-sm text-slate-400">Verified statistical breakdown, fair odds &amp; prediction limitations</p>
        </div>
        <a href="{{ route('dashboard.sports') }}" wire:navigate class="text-xs text-blue-400 hover:underline">← Back to NEXUS BET AI</a>
    </div>

    @if(! $fixture)
        <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-8 text-center text-sm text-slate-400">
            No upcoming fixture selected or synchronized yet. Configure an authorized sports data provider in NEXUS BET AI → Data Providers.
        </div>
    @else
        <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] p-6 space-y-4">
            <div class="flex flex-wrap items-center justify-between gap-2">
                <div class="text-xl font-bold">{{ $fixture->home_team }} vs {{ $fixture->away_team }}</div>
                <span class="px-3 py-1 rounded-full text-xs font-semibold bg-blue-500/15 text-blue-400">{{ $fixture->competition_code }} · {{ strtoupper($fixture->status) }}</span>
            </div>
            <div class="text-xs text-slate-400">Kickoff (UTC): {{ $fixture->kickoff_utc }} · Source: {{ $fixture->provider_source ?? 'N/A' }}</div>

            @if($prediction)
                <div class="grid grid-cols-1 md:grid-cols-4 gap-3 text-xs pt-2">
                    <div class="p-3 rounded-xl bg-slate-100/70 dark:bg-[#111b33]">Predicted: <span class="font-bold">{{ $prediction->predicted_outcome }}</span></div>
                    <div class="p-3 rounded-xl bg-slate-100/70 dark:bg-[#111b33]">Model Prob: <span class="font-mono font-bold">{{ number_format((float) $prediction->model_probability * 100, 1) }}%</span></div>
                    <div class="p-3 rounded-xl bg-slate-100/70 dark:bg-[#111b33]">Fair Odds: <span class="font-mono font-bold">{{ number_format((float) $prediction->fair_odds, 2) }}</span></div>
                    <div class="p-3 rounded-xl bg-slate-100/70 dark:bg-[#111b33]">Quality: <span class="font-mono font-bold">{{ number_format((float) $prediction->quality_score, 0) }}/100</span></div>
                </div>
            @endif
        </div>
    @endif
</div>
