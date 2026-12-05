<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="csrf-token" content="{{ csrf_token() }}">
    <title>{{ $title ?? 'Nexus AI Trader' }} — Institutional Crypto Platform</title>
    <script>
        window.applyNexusTheme = function () {
            const isDark = localStorage.getItem('nexus_theme') !== 'light';
            document.documentElement.classList.toggle('dark', isDark);
            return isDark;
        };
        window.applyNexusTheme();
        if (!window.__nexusThemeListenerBound) {
            window.__nexusThemeListenerBound = true;
            document.addEventListener('livewire:navigated', () => window.applyNexusTheme());
        }
    </script>
    <link rel="icon" type="image/svg+xml" href="/favicon.svg">
    <link rel="icon" href="/favicon.ico" sizes="32x32">
    @vite(['resources/css/app.css', 'resources/js/app.js'])
    @livewireStyles
</head>
<body class="bg-slate-50 text-slate-900 dark:bg-[#060b16] dark:text-slate-100 font-sans antialiased selection:bg-blue-500/30">
    @php
        $tradingMode = \Illuminate\Support\Facades\DB::table('bot_settings')
            ->where('setting_key', 'trading_mode')->value('setting_value') ?? 'paper';
        $isSimulated = $tradingMode !== 'live';
    @endphp

    <div class="min-h-screen flex relative" x-data="{ mobileMenuOpen: false }" x-on:livewire:navigated.window="mobileMenuOpen = false">
        <!-- Mobile Backdrop -->
        <div x-show="mobileMenuOpen"
             x-transition.opacity
             @click="mobileMenuOpen = false"
             class="fixed inset-0 z-30 bg-black/60 backdrop-blur-xs lg:hidden"
             style="display: none;"></div>

        <!-- Sidebar -->
        <aside :class="mobileMenuOpen ? 'translate-x-0' : '-translate-x-full'"
               class="fixed inset-y-0 left-0 z-40 w-64 shrink-0 border-r border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] flex flex-col transform transition-transform duration-200 ease-out lg:static lg:translate-x-0">
            <div class="h-16 px-5 flex items-center justify-between border-b border-slate-200 dark:border-[#1a2747]">
                <div class="flex items-center gap-3">
                    <div class="w-9 h-9 rounded-xl bg-gradient-to-br from-blue-500 to-indigo-600 shadow-lg shadow-blue-600/25 flex items-center justify-center font-bold text-white text-sm">
                        N
                    </div>
                    <div>
                        <div class="font-bold tracking-tight text-sm leading-tight">NEXUS AI TRADER</div>
                        <div class="text-[10px] uppercase tracking-widest text-blue-400 font-semibold">Quant Spot Engine</div>
                    </div>
                </div>
                <button @click="mobileMenuOpen = false" class="lg:hidden p-1.5 rounded-lg text-slate-400 hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-[#111b33]" aria-label="Close menu">
                    <svg class="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
                        <path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12" />
                    </svg>
                </button>
            </div>

            <nav class="flex-1 p-3 space-y-1 text-sm">
                @php
                    $navItems = [
                        ['route' => 'dashboard.overview', 'label' => 'Overview', 'icon' => 'M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6'],
                        ['route' => 'dashboard.terminal', 'label' => 'Live Trading Terminal', 'icon' => 'M7 12l3-3 3 3 4-4M8 21l4-4 4 4M3 4h18M4 4h16v12a1 1 0 01-1 1H5a1 1 0 01-1-1V4z'],
                        ['route' => 'dashboard.forex', 'label' => 'Forex Trading', 'icon' => 'M12 8c-1.657 0-3 .895-3 2s1.343 2 3 2 3 .895 3 2-1.343 2-3 2m0-8c1.11 0 2.08.402 2.599 1M12 8V7m0 1v8m0 0v1m0-1c-1.11 0-2.08-.402-2.599-1M21 12a9 9 0 11-18 0 9 9 0 0118 0z'],
                        ['route' => 'dashboard.economic-calendar', 'label' => 'Economic Calendar', 'icon' => 'M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z'],
                        ['route' => 'dashboard.nexus-alpha', 'label' => 'NEXUS ALPHA Agent', 'icon' => 'M13 10V3L4 14h7v7l9-11h-7z'],
                        ['route' => 'dashboard.sports', 'label' => 'NEXUS BET AI', 'icon' => 'M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z'],
                        ['route' => 'dashboard.autonomous', 'label' => 'Autonomous Engine', 'icon' => 'M13 10V3L4 14h7v7l9-11h-7z'],
                        ['route' => 'dashboard.ai-center', 'label' => 'AI Intelligence Center', 'icon' => 'M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z'],
                        ['route' => 'dashboard.strategies', 'label' => 'Strategy Management', 'icon' => 'M11 4a2 2 0 114 0v1a1 1 0 001 1h3a1 1 0 011 1v3a1 1 0 01-1 1h-1a2 2 0 100 4h1a1 1 0 011 1v3a1 1 0 01-1 1h-3a1 1 0 01-1-1v-1a2 2 0 10-4 0v1a1 1 0 01-1 1H7a1 1 0 01-1-1v-3a1 1 0 00-1-1H4a2 2 0 110-4h1a1 1 0 001-1V7a1 1 0 011-1h3a1 1 0 001-1V4z'],
                        ['route' => 'dashboard.backtesting', 'label' => 'Backtesting Laboratory', 'icon' => 'M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z'],
                        ['route' => 'dashboard.risk', 'label' => 'Risk Management Center', 'icon' => 'M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z'],
                        ['route' => 'dashboard.settings', 'label' => 'Settings & Security', 'icon' => 'M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z'],
                    ];
                @endphp
                @foreach ($navItems as $item)
                    @php $active = request()->routeIs($item['route']); @endphp
                    <a href="{{ route($item['route']) }}" wire:navigate
                       class="flex items-center gap-3 px-3 py-2.5 rounded-xl transition-all {{ $active ? 'bg-blue-600/15 text-blue-400 font-medium border border-blue-500/30 shadow-sm shadow-blue-500/10' : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-[#111b33] hover:text-slate-900 dark:hover:text-slate-200' }}">
                        <svg class="w-4 h-4 shrink-0 {{ $active ? 'text-blue-400' : 'text-slate-400' }}" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.75">
                            <path stroke-linecap="round" stroke-linejoin="round" d="{{ $item['icon'] }}" />
                        </svg>
                        <span>{{ $item['label'] }}</span>
                    </a>
                @endforeach
            </nav>

            <div class="p-4 border-t border-slate-200 dark:border-[#1a2747] text-xs space-y-3">
                <div class="flex items-center justify-between"
                     x-data="{ darkMode: localStorage.getItem('nexus_theme') !== 'light' }"
                     x-on:livewire:navigated.window="darkMode = window.applyNexusTheme()">
                    <span class="text-slate-400">Theme</span>
                    <button @click="darkMode = !darkMode; localStorage.setItem('nexus_theme', darkMode ? 'dark' : 'light'); window.applyNexusTheme()"
                            class="px-2.5 py-1 rounded-lg bg-slate-200 dark:bg-[#111b33] border border-slate-300 dark:border-[#1a2747] text-slate-700 dark:text-slate-300 transition">
                        <span x-text="darkMode ? 'Dark Navy' : 'Light'"></span>
                    </button>
                </div>
                @auth
                    <div class="pt-2 border-t border-slate-200 dark:border-[#1a2747] flex items-center justify-between">
                        <div class="min-w-0">
                            <div class="font-medium truncate text-slate-800 dark:text-slate-200">{{ auth()->user()->name }}</div>
                            <div class="text-[10px] uppercase tracking-wider text-blue-400">{{ auth()->user()->role->value ?? auth()->user()->role }}</div>
                        </div>
                        <form method="POST" action="{{ route('logout') }}">
                            @csrf
                            <button type="submit" class="px-2 py-1 rounded bg-rose-500/10 text-rose-400 hover:bg-rose-500/20 text-[11px] font-medium">
                                Exit
                            </button>
                        </form>
                    </div>
                @endauth
            </div>
        </aside>

        <!-- Main Content -->
        <div class="flex-1 flex flex-col min-w-0 bg-[radial-gradient(ellipse_at_top_right,_rgba(37,99,235,0.08),_transparent_45%)]">
            <header class="min-h-14 px-4 sm:px-6 py-2 border-b border-slate-200 dark:border-[#1a2747] bg-white/80 dark:bg-[#0b1222]/85 backdrop-blur flex flex-wrap items-center justify-between gap-2 sticky top-0 z-20">
                <div class="flex items-center gap-2.5 min-w-0">
                    <button @click="mobileMenuOpen = true"
                            class="lg:hidden p-2 -ml-1 rounded-lg border border-slate-200 dark:border-[#1a2747] bg-slate-100 dark:bg-[#111b33] text-slate-600 dark:text-slate-300"
                            aria-label="Open navigation menu">
                        <svg class="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
                            <path stroke-linecap="round" stroke-linejoin="round" d="M4 6h16M4 12h16M4 18h16" />
                        </svg>
                    </button>
                    <span class="inline-flex items-center gap-1.5 sm:gap-2 px-2.5 sm:px-3 py-1 rounded-full text-[10px] sm:text-xs font-semibold uppercase tracking-wide truncate {{ $isSimulated ? 'bg-amber-500/15 text-amber-400 border border-amber-500/30' : 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/30' }}">
                        <span class="w-1.5 h-1.5 rounded-full shrink-0 {{ $isSimulated ? 'bg-amber-400 animate-pulse' : 'bg-emerald-400 animate-pulse' }}"></span>
                        <span class="truncate">{{ strtoupper($tradingMode) }} MODE {{ $isSimulated ? '(SIMULATED' : '(LIVE)' }}<span class="hidden sm:inline">{{ $isSimulated ? ' — NO REAL FUNDS' : '' }}</span>{{ $isSimulated ? ')' : '' }}</span>
                    </span>
                </div>
                <div class="text-[11px] sm:text-xs text-slate-400 font-mono tabular-nums shrink-0"
                     x-data="{ utcNow: '{{ now()->utc()->format('Y-m-d H:i') }}' }"
                     x-init="const tick = () => { utcNow = new Date().toISOString().slice(0, 16).replace('T', ' '); }; tick(); setInterval(tick, 10000)">
                    UTC <span x-text="utcNow"></span>
                </div>
            </header>

            <main class="flex-1 p-4 sm:p-6 overflow-y-auto">
                {{ $slot }}
            </main>
        </div>
    </div>

    @livewireScripts
</body>
</html>
