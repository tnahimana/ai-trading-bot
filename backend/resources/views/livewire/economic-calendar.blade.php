<div wire:poll.15s class="space-y-6">
    <div class="flex flex-wrap items-center justify-between gap-4">
        <div>
            <h1 class="text-2xl font-bold tracking-tight">Macroeconomic Calendar & News Blackout Guard</h1>
            <p class="text-sm text-slate-400">Tracks scheduled high-impact releases with anti-lookahead publication timestamps</p>
        </div>

        <div class="flex items-center gap-3">
            <select wire:model.live="currencyFilter" class="rounded-xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0d152a] px-3 py-2 text-xs">
                <option value="all">All Currencies</option>
                @foreach(['USD','EUR','GBP','JPY','CHF','AUD','CAD','NZD'] as $ccy)
                    <option value="{{ $ccy }}">{{ $ccy }}</option>
                @endforeach
            </select>

            <select wire:model.live="impactFilter" class="rounded-xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0d152a] px-3 py-2 text-xs">
                <option value="all">All Impacts</option>
                <option value="high">High Impact</option>
                <option value="medium">Medium Impact</option>
                <option value="low">Low Impact</option>
            </select>
        </div>
    </div>

    <div class="rounded-2xl border border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0d152a] p-5 overflow-x-auto">
        <table class="w-full text-sm">
            <thead>
                <tr class="text-left text-xs uppercase text-slate-400 border-b border-slate-200 dark:border-[#1a2747]">
                    <th class="py-2 pr-4">Scheduled (UTC)</th>
                    <th class="py-2 pr-4">Currency</th>
                    <th class="py-2 pr-4">Impact</th>
                    <th class="py-2 pr-4">Event</th>
                    <th class="py-2 pr-4">Forecast</th>
                    <th class="py-2 pr-4">Previous</th>
                    <th class="py-2 pr-4">Actual</th>
                    <th class="py-2">Blackout</th>
                </tr>
            </thead>
            <tbody class="divide-y divide-slate-200/60 dark:divide-[#1a2747]/60">
                @forelse($events as $ev)
                    <tr>
                        <td class="py-2.5 pr-4 font-mono text-xs">{{ \Carbon\Carbon::parse($ev->scheduled_utc)->format('Y-m-d H:i') }}</td>
                        <td class="py-2.5 pr-4 font-mono font-semibold">{{ $ev->currency }}</td>
                        <td class="py-2.5 pr-4">
                            <span class="px-2 py-0.5 rounded text-xs uppercase font-semibold {{ $ev->impact === 'high' ? 'bg-rose-500/20 text-rose-400' : ($ev->impact === 'medium' ? 'bg-amber-500/20 text-amber-400' : 'bg-slate-500/20 text-slate-400') }}">
                                {{ $ev->impact }}
                            </span>
                        </td>
                        <td class="py-2.5 pr-4 font-medium">{{ $ev->title }}</td>
                        <td class="py-2.5 pr-4 font-mono text-slate-400">{{ $ev->forecast_value ?? '—' }}</td>
                        <td class="py-2.5 pr-4 font-mono text-slate-400">{{ $ev->previous_value ?? '—' }}</td>
                        <td class="py-2.5 pr-4 font-mono font-semibold">{{ $ev->actual_value ?? 'Pending' }}</td>
                        <td class="py-2.5 text-xs text-slate-400">-{{ $ev->blackout_before_minutes }}m / +{{ $ev->blackout_after_minutes }}m</td>
                    </tr>
                @empty
                    <tr>
                        <td colspan="8" class="py-8 text-center text-slate-400">No macroeconomic events recorded yet.</td>
                    </tr>
                @endforelse
            </tbody>
        </table>
    </div>
</div>
