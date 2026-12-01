import { createChart, ColorType, CandlestickSeries, AreaSeries } from 'lightweight-charts';

window.NexusCharts = {
    createCandlestickChart(container, candles = []) {
        if (!container) return null;
        const chart = createChart(container, {
            layout: {
                background: { type: ColorType.Solid, color: '#0b1222' },
                textColor: '#94a3b8',
            },
            grid: {
                vertLines: { color: '#1a2747' },
                horzLines: { color: '#1a2747' },
            },
            width: container.clientWidth,
            height: 420,
            timeScale: { timeVisible: true, secondsVisible: false },
        });

        const series = chart.addSeries(CandlestickSeries, {
            upColor: '#10b981',
            downColor: '#ef4444',
            borderVisible: false,
            wickUpColor: '#10b981',
            wickDownColor: '#ef4444',
        });

        if (candles.length > 0) {
            series.setData(candles);
        }

        const resizeObserver = new ResizeObserver(() => {
            chart.applyOptions({ width: container.clientWidth });
        });
        resizeObserver.observe(container);

        return { chart, series, ws: null };
    },

    connectKlineStream(chartInstance, symbol, timeframe, onTick) {
        if (!chartInstance || !symbol || !timeframe) return;
        if (chartInstance.ws) {
            chartInstance.ws.close();
            chartInstance.ws = null;
        }

        const streamSymbol = symbol.replace('/', '').toLowerCase();
        const url = `wss://stream.testnet.binance.vision/ws/${streamSymbol}@kline_${timeframe}`;
        const ws = new WebSocket(url);

        ws.onmessage = (event) => {
            try {
                const payload = JSON.parse(event.data);
                if (!payload.k) return;
                const k = payload.k;
                const bar = {
                    time: Math.floor(k.t / 1000),
                    open: parseFloat(k.o),
                    high: parseFloat(k.h),
                    low: parseFloat(k.l),
                    close: parseFloat(k.c),
                };
                chartInstance.series.update(bar);
                if (typeof onTick === 'function') {
                    onTick(bar);
                }
            } catch (_) {}
        };

        chartInstance.ws = ws;
    },

    createEquityChart(container, points = []) {
        if (!container) return null;
        const chart = createChart(container, {
            layout: {
                background: { type: ColorType.Solid, color: '#0b1222' },
                textColor: '#94a3b8',
            },
            grid: {
                vertLines: { color: '#1a2747' },
                horzLines: { color: '#1a2747' },
            },
            width: container.clientWidth,
            height: 280,
        });

        const series = chart.addSeries(AreaSeries, {
            lineColor: '#3b82f6',
            topColor: 'rgba(59, 130, 246, 0.35)',
            bottomColor: 'rgba(59, 130, 246, 0.02)',
        });

        if (points.length > 0) {
            series.setData(points);
        }

        const resizeObserver = new ResizeObserver(() => {
            chart.applyOptions({ width: container.clientWidth });
        });
        resizeObserver.observe(container);

        return { chart, series };
    }
};
