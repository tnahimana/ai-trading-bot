import { createChart, createSeriesMarkers, ColorType, CandlestickSeries, AreaSeries } from 'lightweight-charts';

window.NexusCharts = {
    createCandlestickChart(container, candles = [], markers = []) {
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
            timeScale: { timeVisible: true, secondsVisible: false, rightOffset: 4 },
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
            chart.timeScale().scrollToRealTime();
        }

        const markersPlugin = createSeriesMarkers(series, markers);

        const resizeObserver = new ResizeObserver(() => {
            chart.applyOptions({ width: container.clientWidth });
        });
        resizeObserver.observe(container);

        return { chart, series, markersPlugin, ws: null, pollTimer: null, depthTimer: null };
    },

    setMarkers(chartInstance, markers = []) {
        if (chartInstance && chartInstance.markersPlugin) {
            chartInstance.markersPlugin.setMarkers(markers);
        }
    },

    connectKlineStream(chartInstance, symbol, timeframe, onTick) {
        if (!chartInstance || !symbol || !timeframe) return;
        if (chartInstance.ws) {
            chartInstance.ws.onclose = null;
            chartInstance.ws.close();
            chartInstance.ws = null;
        }
        if (chartInstance.pollTimer) {
            clearInterval(chartInstance.pollTimer);
            chartInstance.pollTimer = null;
        }

        const exchangeSymbol = symbol.replace('/', '').toUpperCase();
        const streamSymbol = exchangeSymbol.toLowerCase();
        const wsUrls = [
            `wss://data-stream.binance.vision/ws/${streamSymbol}@kline_${timeframe}`,
            `wss://stream.binance.com:9443/ws/${streamSymbol}@kline_${timeframe}`,
        ];

        const applyBar = (bar) => {
            chartInstance.series.update(bar);
            if (typeof onTick === 'function') {
                onTick(bar);
            }
        };

        const startRestFallback = () => {
            if (chartInstance.pollTimer) return;
            const fetchLatest = async () => {
                try {
                    const res = await fetch(
                        `https://data-api.binance.vision/api/v3/klines?symbol=${exchangeSymbol}&interval=${timeframe}&limit=2`
                    );
                    if (!res.ok) return;
                    const rows = await res.json();
                    for (const k of rows) {
                        applyBar({
                            time: Math.floor(Number(k[0]) / 1000),
                            open: parseFloat(k[1]),
                            high: parseFloat(k[2]),
                            low: parseFloat(k[3]),
                            close: parseFloat(k[4]),
                        });
                    }
                } catch (_) {}
            };
            fetchLatest();
            chartInstance.pollTimer = setInterval(fetchLatest, 3000);
        };

        const connectAt = (idx) => {
            if (idx >= wsUrls.length) {
                startRestFallback();
                return;
            }
            try {
                const ws = new WebSocket(wsUrls[idx]);
                let receivedMessage = false;

                ws.onmessage = (event) => {
                    try {
                        const payload = JSON.parse(event.data);
                        if (!payload.k) return;
                        receivedMessage = true;
                        const k = payload.k;
                        applyBar({
                            time: Math.floor(k.t / 1000),
                            open: parseFloat(k.o),
                            high: parseFloat(k.h),
                            low: parseFloat(k.l),
                            close: parseFloat(k.c),
                        });
                    } catch (_) {}
                };

                ws.onerror = () => ws.close();
                ws.onclose = () => {
                    if (!receivedMessage) {
                        connectAt(idx + 1);
                    } else {
                        startRestFallback();
                    }
                };

                chartInstance.ws = ws;
            } catch (_) {
                connectAt(idx + 1);
            }
        };

        connectAt(0);
    },

    connectOrderBook(chartInstance, symbol, onDepth) {
        if (!chartInstance || !symbol || typeof onDepth !== 'function') return;
        if (chartInstance.depthTimer) {
            clearInterval(chartInstance.depthTimer);
            chartInstance.depthTimer = null;
        }
        const exchangeSymbol = symbol.replace('/', '').toUpperCase();
        const fetchDepth = async () => {
            try {
                const res = await fetch(
                    `https://data-api.binance.vision/api/v3/depth?symbol=${exchangeSymbol}&limit=8`
                );
                if (!res.ok) return;
                const data = await res.json();
                onDepth({
                    asks: (data.asks || []).slice(0, 8).reverse(),
                    bids: (data.bids || []).slice(0, 8),
                });
            } catch (_) {}
        };
        fetchDepth();
        chartInstance.depthTimer = setInterval(fetchDepth, 3000);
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
