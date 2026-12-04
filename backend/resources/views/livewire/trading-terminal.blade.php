<div class="space-y-6">
    <div class="flex flex-wrap items-center justify-between gap-4">
        <h1 class="text-xl font-semibold tracking-tight">Live Trading Terminal</h1>
        <div class="flex items-center gap-2">
            <select wire:model.live="selectedSymbol" class="rounded-lg bg-white dark:bg-[#0b1222] border border-slate-300 dark:border-[#1a2747] px-3 py-1.5 text-sm">
                @foreach ($pairs as $pair)
                    <option value="{{ $pair->symbol }}">{{ $pair->symbol }}</option>
                @endforeach
            </select>
            <select wire:model.live="timeframe" class="rounded-lg bg-white dark:bg-[#0b1222] border border-slate-300 dark:border-[#1a2747] px-3 py-1.5 text-sm">
                @foreach (['1m', '5m', '15m', '1h', '4h', '1d'] as $tf)
                    <option value="{{ $tf }}">{{ $tf }}</option>
                @endforeach
            </select>
        </div>
    </div>

    <!-- Initiate Risk-Gated Trade Panel -->
    <form wire:submit="initiateTrade" class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747] space-y-3">
        <div class="flex flex-wrap items-end gap-3">
            <div class="min-w-[160px] flex-1 sm:flex-none">
                <label class="block text-xs text-slate-400 mb-1">Strategy</label>
                <select wire:model="strategyCode" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-2.5 py-1.5 text-xs">
                    @foreach ($strategies as $s)
                        <option value="{{ $s->code }}">{{ $s->name }}</option>
                    @endforeach
                </select>
            </div>
            <div class="w-28">
                <label class="block text-xs text-slate-400 mb-1">Stop-Loss %</label>
                <input type="text" wire:model="stopLossPct" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-2.5 py-1.5 text-xs font-mono">
            </div>
            <div class="w-28">
                <label class="block text-xs text-slate-400 mb-1">Take-Profit %</label>
                <input type="text" wire:model="takeProfitPct" class="w-full rounded-lg bg-slate-100 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] px-2.5 py-1.5 text-xs font-mono">
            </div>
            <button type="submit" wire:loading.attr="disabled"
                    class="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold">
                <span wire:loading.remove wire:target="initiateTrade">Initiate Risk-Gated BUY ({{ $selectedSymbol }})</span>
                <span wire:loading wire:target="initiateTrade">Evaluating Risk & Executing...</span>
            </button>
        </div>
        @if ($tradeFeedback)
            <div class="p-2.5 rounded-lg text-xs {{ $tradeError ? 'bg-rose-500/15 border border-rose-500/30 text-rose-400' : 'bg-emerald-500/15 border border-emerald-500/30 text-emerald-400' }}">
                {{ $tradeFeedback }}
            </div>
        @endif
    </form>

    <div class="grid grid-cols-1 lg:grid-cols-4 gap-4"
         x-data="{
            chartInstance: null,
            liveClose: {{ $candles->isNotEmpty() ? (float) $candles->last()->close : 0 }},
            streamConnected: false,
            asks: [],
            bids: [],
            renderAndStream(data, markers, symbol, tf) {
                const el = this.$refs.chartContainer;
                if (!el || !window.NexusCharts) return;
                if (!this.chartInstance) {
                    this.chartInstance = window.NexusCharts.createCandlestickChart(el, data, markers);
                } else {
                    this.chartInstance.series.setData(data);
                    window.NexusCharts.setMarkers(this.chartInstance, markers);
                }
                if (data.length > 0) {
                    this.liveClose = data[data.length - 1].close;
                }
                window.NexusCharts.connectKlineStream(this.chartInstance, symbol, tf, (bar) => {
                    this.liveClose = bar.close;
                    this.streamConnected = true;
                });
                window.NexusCharts.connectOrderBook(this.chartInstance, symbol, (depth) => {
                    this.asks = depth.asks;
                    this.bids = depth.bids;
                });
            }
         }"
         x-init="$nextTick(() => renderAndStream(@js($chartCandles), @js($chartMarkers), @js($selectedSymbol), @js($timeframe)))"
         x-effect="renderAndStream(@js($chartCandles), @js($chartMarkers), @js($selectedSymbol), @js($timeframe))">
        <div class="lg:col-span-3 p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
            <div x-ref="chartContainer" class="w-full h-[300px] sm:h-[420px]" wire:ignore></div>
            @if ($candles->isEmpty())
                <p class="mt-2 text-xs text-slate-400">Waiting for live WebSocket candles for {{ $selectedSymbol }} ({{ $timeframe }}).</p>
            @else
                <div class="mt-2 flex items-center justify-between text-xs text-slate-400 font-mono">
                    <span>
                        {{ $selectedSymbol }} ({{ $timeframe }}) — {{ $candles->count() }} candles
                        <span class="ml-2 px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-400" x-show="streamConnected">LIVE WS</span>
                    </span>
                    <span>Latest Close: $<span x-text="Number(liveClose).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })"></span></span>
                </div>
            @endif
        </div>

        <!-- Live Order Book Depth -->
        <div class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747] flex flex-col justify-between">
            <div class="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">Order Book ({{ $selectedSymbol }})</div>
            <div class="space-y-1 font-mono text-[11px] tabular-nums">
                <template x-for="ask in asks" :key="ask[0]">
                    <div class="flex justify-between text-rose-400">
                        <span x-text="Number(ask[0]).toFixed(Number(ask[0]) < 10 ? 4 : 2)"></span>
                        <span class="text-slate-400" x-text="Number(ask[1]).toFixed(4)"></span>
                    </div>
                </template>
                <div class="py-1.5 my-1 border-y border-slate-200 dark:border-[#1a2747] text-center font-bold text-slate-800 dark:text-slate-200">
                    $<span x-text="Number(liveClose).toLocaleString(undefined, { minimumFractionDigits: Number(liveClose) < 10 ? 4 : 2, maximumFractionDigits: Number(liveClose) < 10 ? 4 : 2 })"></span>
                </div>
                <template x-for="bid in bids" :key="bid[0]">
                    <div class="flex justify-between text-emerald-400">
                        <span x-text="Number(bid[0]).toFixed(Number(bid[0]) < 10 ? 4 : 2)"></span>
                        <span class="text-slate-400" x-text="Number(bid[1]).toFixed(4)"></span>
                    </div>
                </template>
            </div>
        </div>
    </div>

    <div class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]" wire:poll.5s>
        <h2 class="text-sm font-semibold mb-3">Open Positions ({{ $openPositions->count() }})</h2>
        @if ($openPositions->isEmpty())
            <p class="text-xs text-slate-400">No open positions.</p>
        @else
            <div class="space-y-2 text-xs">
                @foreach ($openPositions as $pos)
                    @php
                        $entry = (float) $pos->entry_price;
                        $current = (float) ($pos->current_price ?? $pos->entry_price);
                        $qty = (float) $pos->quantity;
                        $uPnl = ($current - $entry) * $qty;
                        $uPct = $entry > 0 ? (($current - $entry) / $entry) * 100 : 0.0;
                    @endphp
                    <div class="flex flex-wrap items-center justify-between gap-2 p-2.5 rounded bg-slate-100 dark:bg-[#111b33]">
                        <div class="flex flex-wrap items-center gap-x-3 gap-y-1">
                            <span class="font-semibold">{{ $pos->symbol }}</span>
                            <span class="font-mono text-slate-400">Qty: {{ number_format($qty, 6) }} @ ${{ number_format($entry, $entry < 10 ? 4 : 2) }}</span>
                            <span class="font-mono text-slate-400">Now: ${{ number_format($current, $current < 10 ? 4 : 2) }}</span>
                            <span class="font-mono font-semibold {{ $uPnl >= 0 ? 'text-emerald-400' : 'text-rose-400' }}">
                                {{ $uPnl >= 0 ? '+' : '' }}${{ number_format($uPnl, 2) }} ({{ $uPct >= 0 ? '+' : '' }}{{ number_format($uPct, 2) }}%)
                            </span>
                            <span class="font-mono text-slate-400">SL: ${{ number_format((float) $pos->stop_loss_price, 2) }} / TP: ${{ number_format((float) $pos->take_profit_price, 2) }}</span>
                        </div>
                        <button wire:click="terminatePosition({{ $pos->id }})"
                                wire:confirm="Close {{ $pos->symbol }} position at market price?"
                                class="px-3 py-1 rounded bg-rose-600 hover:bg-rose-500 text-white text-xs font-semibold">
                            Terminate Trade
                        </button>
                    </div>
                @endforeach
            </div>
        @endif
    </div>

    <div class="grid grid-cols-1 lg:grid-cols-2 gap-4" wire:poll.5s>
        <div class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
            <h2 class="text-sm font-semibold mb-3">Recent AI Trading Signals</h2>
            @if ($recentSignals->isEmpty())
                <p class="text-xs text-slate-400">No trading signals generated yet.</p>
            @else
                <div class="space-y-2 text-xs">
                    @foreach ($recentSignals as $sig)
                        <div class="flex items-center justify-between p-2 rounded bg-slate-100 dark:bg-[#111b33]">
                            <span class="font-semibold">{{ $sig->symbol }} — {{ $sig->signal }} ({{ $sig->market_regime }})</span>
                            <span class="font-mono text-slate-400">Conf: {{ number_format((float) $sig->confidence * 100, 1) }}%</span>
                        </div>
                    @endforeach
                </div>
            @endif
        </div>

        <div class="p-4 rounded-xl bg-white dark:bg-[#0b1222] border border-slate-200 dark:border-[#1a2747]">
            <h2 class="text-sm font-semibold mb-3">Order History</h2>
            @if ($recentOrders->isEmpty())
                <p class="text-xs text-slate-400">No orders recorded yet.</p>
            @else
                <div class="space-y-2 text-xs">
                    @foreach ($recentOrders as $order)
                        <div class="flex items-center justify-between p-2 rounded bg-slate-100 dark:bg-[#111b33]">
                            <span>{{ $order->symbol }} {{ $order->side }} ({{ $order->status }}) @ ${{ number_format((float) ($order->avg_fill_price ?? 0), 2) }}</span>
                            <span class="font-mono">{{ number_format((float) $order->filled_qty, 6) }} / {{ number_format((float) $order->requested_qty, 6) }}</span>
                        </div>
                    @endforeach
                </div>
            @endif
        </div>
    </div>
</div>
