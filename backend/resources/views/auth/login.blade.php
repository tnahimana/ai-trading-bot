<!DOCTYPE html>
<html lang="en" class="dark">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Sign In — Nexus AI Trader</title>
    <link rel="icon" type="image/svg+xml" href="/favicon.svg">
    <link rel="icon" href="/favicon.ico" sizes="32x32">
    @vite(['resources/css/app.css', 'resources/js/app.js'])
</head>
<body class="bg-[#060b16] text-slate-100 min-h-screen flex items-center justify-center p-4 sm:p-6 antialiased selection:bg-blue-500/30 relative overflow-hidden">
    <!-- Ambient Background Glows -->
    <div class="pointer-events-none fixed inset-0 overflow-hidden">
        <div class="absolute -top-40 -left-40 w-96 h-96 rounded-full bg-blue-600/15 blur-3xl"></div>
        <div class="absolute -bottom-40 -right-40 w-96 h-96 rounded-full bg-indigo-600/15 blur-3xl"></div>
        <div class="absolute inset-0 bg-[radial-gradient(ellipse_at_top,_rgba(37,99,235,0.08),_transparent_60%)]"></div>
    </div>

    <div class="relative w-full max-w-4xl grid grid-cols-1 lg:grid-cols-12 rounded-2xl bg-[#0b1222]/90 backdrop-blur-xl border border-[#1a2747] shadow-2xl shadow-black/50 overflow-hidden">
        <!-- Left Brand & Platform Overview -->
        <div class="hidden lg:flex lg:col-span-5 flex-col justify-between p-8 bg-gradient-to-br from-[#0f1930] via-[#0b1222] to-[#080e1c] border-r border-[#1a2747]">
            <div class="space-y-8">
                <div class="flex items-center gap-3">
                    <div class="relative w-10 h-10 rounded-xl bg-gradient-to-br from-blue-500 to-indigo-600 shadow-lg shadow-blue-600/30 flex items-center justify-center font-bold text-white text-base">
                        N
                        <span class="absolute -top-1 -right-1 w-2.5 h-2.5 rounded-full bg-emerald-400 ring-2 ring-[#0b1222]"></span>
                    </div>
                    <div>
                        <div class="font-bold tracking-tight text-sm leading-tight text-white">NEXUS AI TRADER</div>
                        <div class="text-[10px] uppercase tracking-widest text-blue-400 font-semibold">Quant Spot Engine</div>
                    </div>
                </div>

                <div class="space-y-3">
                    <h2 class="text-2xl font-bold tracking-tight text-white leading-snug">
                        Autonomous spot execution &amp; deterministic risk control.
                    </h2>
                    <p class="text-xs text-slate-400 leading-relaxed">
                        Institutional management plane for multi-strategy backtesting, ML regime classification, and real-time order telemetry.
                    </p>
                </div>

                <div class="space-y-4 pt-2">
                    <div class="flex items-start gap-3">
                        <div class="w-7 h-7 rounded-lg bg-blue-500/10 border border-blue-500/25 flex items-center justify-center shrink-0 text-blue-400">
                            <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
                                <path stroke-linecap="round" stroke-linejoin="round" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
                            </svg>
                        </div>
                        <div>
                            <div class="text-xs font-semibold text-slate-200">Multi-Strategy Backtest Gate</div>
                            <div class="text-[11px] text-slate-400">Validates 15m &amp; 1h strategies before any autonomous entry.</div>
                        </div>
                    </div>

                    <div class="flex items-start gap-3">
                        <div class="w-7 h-7 rounded-lg bg-emerald-500/10 border border-emerald-500/25 flex items-center justify-center shrink-0 text-emerald-400">
                            <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
                                <path stroke-linecap="round" stroke-linejoin="round" d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
                            </svg>
                        </div>
                        <div>
                            <div class="text-xs font-semibold text-slate-200">Fail-Closed Risk Engine</div>
                            <div class="text-[11px] text-slate-400">Hard stop-loss, trailing stops, drawdown caps &amp; profit-lock.</div>
                        </div>
                    </div>

                    <div class="flex items-start gap-3">
                        <div class="w-7 h-7 rounded-lg bg-indigo-500/10 border border-indigo-500/25 flex items-center justify-center shrink-0 text-indigo-400">
                            <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
                                <path stroke-linecap="round" stroke-linejoin="round" d="M13 10V3L4 14h7v7l9-11h-7z" />
                            </svg>
                        </div>
                        <div>
                            <div class="text-xs font-semibold text-slate-200">Live Market Telemetry</div>
                            <div class="text-[11px] text-slate-400">Real-time WebSocket candlesticks, order book depth &amp; ML signals.</div>
                        </div>
                    </div>
                </div>
            </div>

            <div class="pt-6 border-t border-[#1a2747]/80 flex items-center justify-between text-[11px] text-slate-400">
                <span class="inline-flex items-center gap-1.5">
                    <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
                    Spot-Only Architecture
                </span>
                <span class="font-mono text-slate-500">v2.0</span>
            </div>
        </div>

        <!-- Right Sign-In Form -->
        <div class="lg:col-span-7 p-6 sm:p-10 flex flex-col justify-center space-y-6">
            <!-- Mobile Brand Header -->
            <div class="flex items-center gap-3 lg:hidden">
                <div class="relative w-9 h-9 rounded-xl bg-gradient-to-br from-blue-500 to-indigo-600 shadow-lg shadow-blue-600/25 flex items-center justify-center font-bold text-white text-sm">
                    N
                    <span class="absolute -top-0.5 -right-0.5 w-2 h-2 rounded-full bg-emerald-400 ring-2 ring-[#0b1222]"></span>
                </div>
                <div>
                    <div class="font-bold tracking-tight text-sm leading-tight text-white">NEXUS AI TRADER</div>
                    <div class="text-[10px] uppercase tracking-widest text-blue-400 font-semibold">Quant Spot Engine</div>
                </div>
            </div>

            <div>
                <h1 class="text-xl sm:text-2xl font-bold tracking-tight text-white">Sign in to your trading desk</h1>
                <p class="text-xs text-slate-400 mt-1">Enter your credentials to access the live terminal, backtests, and risk controls.</p>
            </div>

            @if ($errors->any())
                <div class="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-400 text-xs flex items-center gap-2">
                    <svg class="w-4 h-4 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
                        <path stroke-linecap="round" stroke-linejoin="round" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                    </svg>
                    <span>{{ $errors->first() }}</span>
                </div>
            @endif

            <form method="POST" action="{{ route('login.attempt') }}" class="space-y-4">
                @csrf
                <div>
                    <label for="email" class="block text-xs font-medium text-slate-300 mb-1.5">Email Address</label>
                    <div class="relative">
                        <span class="pointer-events-none absolute inset-y-0 left-3 flex items-center text-slate-500">
                            <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.75">
                                <path stroke-linecap="round" stroke-linejoin="round" d="M3 8l7.89 5.26a2 2 0 002.22 0L21 8M5 19h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" />
                            </svg>
                        </span>
                        <input id="email" type="email" name="email" value="{{ old('email') }}" required autofocus autocomplete="email"
                               placeholder="trader@electrixhub.com"
                               class="w-full rounded-xl bg-[#111b33] border border-[#1a2747] pl-10 pr-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 transition">
                    </div>
                </div>

                <div x-data="{ showPassword: false }">
                    <label for="password" class="block text-xs font-medium text-slate-300 mb-1.5">Password</label>
                    <div class="relative">
                        <span class="pointer-events-none absolute inset-y-0 left-3 flex items-center text-slate-500">
                            <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.75">
                                <path stroke-linecap="round" stroke-linejoin="round" d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z" />
                            </svg>
                        </span>
                        <input id="password" :type="showPassword ? 'text' : 'password'" name="password" required autocomplete="current-password"
                               placeholder="••••••••••••"
                               class="w-full rounded-xl bg-[#111b33] border border-[#1a2747] pl-10 pr-10 py-2.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 transition">
                        <button type="button" @click="showPassword = !showPassword"
                                class="absolute inset-y-0 right-3 flex items-center text-slate-400 hover:text-slate-200 transition"
                                aria-label="Toggle password visibility">
                            <svg x-show="!showPassword" class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.75">
                                <path stroke-linecap="round" stroke-linejoin="round" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                                <path stroke-linecap="round" stroke-linejoin="round" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" />
                            </svg>
                            <svg x-show="showPassword" x-cloak class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.75">
                                <path stroke-linecap="round" stroke-linejoin="round" d="M13.875 18.825A10.05 10.05 0 0112 19c-4.478 0-8.268-2.943-9.543-7a9.97 9.97 0 011.563-3.029m5.858.908a3 3 0 114.243 4.243M9.878 9.878l4.242 4.242M9.88 9.88l-3.29-3.29m7.532 7.532l3.29 3.29M3 3l3.59 3.59m0 0A9.953 9.953 0 0112 5c4.478 0 8.268 2.943 9.543 7a10.025 10.025 0 01-4.132 5.411m0 0L21 21" />
                            </svg>
                        </button>
                    </div>
                </div>

                <button type="submit"
                        class="w-full py-2.5 px-4 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 text-white text-sm font-semibold shadow-lg shadow-blue-600/25 flex items-center justify-center gap-2 transition cursor-pointer">
                    <span>Sign In</span>
                    <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
                        <path stroke-linecap="round" stroke-linejoin="round" d="M14 5l7 7m0 0l-7 7m7-7H3" />
                    </svg>
                </button>
            </form>

            <div class="pt-4 border-t border-[#1a2747]/70 flex items-center justify-between text-[11px] text-slate-500">
                <span>Protected by CSRF &amp; fail-closed risk guardrails</span>
                <span class="font-mono">HTTPS</span>
            </div>
        </div>
    </div>
</body>
</html>
