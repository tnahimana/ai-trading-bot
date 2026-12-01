<!DOCTYPE html>
<html lang="en" x-data="{ darkMode: localStorage.getItem('nexus_theme') !== 'light' }" :class="{ 'dark': darkMode }">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="csrf-token" content="{{ csrf_token() }}">
    <title>{{ $title ?? 'Nexus AI Trader' }} — Institutional Crypto Platform</title>
    @vite(['resources/css/app.css', 'resources/js/app.js'])
    @livewireStyles
</head>
<body class="bg-slate-50 text-slate-900 dark:bg-[#060b16] dark:text-slate-100 font-sans antialiased">
    @php
        $tradingMode = \Illuminate\Support\Facades\DB::table('bot_settings')
            ->where('setting_key', 'trading_mode')->value('setting_value') ?? 'paper';
        $isSimulated = $tradingMode !== 'live';
    @endphp

    <div class="min-h-screen flex">
        <!-- Sidebar -->
        <aside class="w-64 shrink-0 border-r border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] flex flex-col">
            <div class="h-16 px-5 flex items-center justify-between border-b border-slate-200 dark:border-[#1a2747]">
                <div class="flex items-center gap-2.5">
                    <div class="w-8 h-8 rounded-lg bg-blue-600 flex items-center justify-center font-bold text-white text-sm">N</div>
                    <div>
                        <div class="font-bold tracking-tight text-sm">NEXUS AI TRADER</div>
                        <div class="text-[10px] uppercase tracking-wider text-blue-400">Quant Spot Engine</div>
                    </div>
                </div>
            </div>

            <nav class="flex-1 p-3 space-y-1 text-sm">
                @php
                    $navItems = [
                        ['route' => 'dashboard.overview', 'label' => 'Overview'],
                        ['route' => 'dashboard.terminal', 'label' => 'Live Trading Terminal'],
                        ['route' => 'dashboard.ai-center', 'label' => 'AI Intelligence Center'],
                        ['route' => 'dashboard.strategies', 'label' => 'Strategy Management'],
                        ['route' => 'dashboard.backtesting', 'label' => 'Backtesting Laboratory'],
                        ['route' => 'dashboard.risk', 'label' => 'Risk Management Center'],
                        ['route' => 'dashboard.settings', 'label' => 'Settings & Security'],
                    ];
                @endphp
                @foreach ($navItems as $item)
                    <a href="{{ route($item['route']) }}" wire:navigate
                       class="flex items-center px-3 py-2.5 rounded-lg transition-colors {{ request()->routeIs($item['route']) ? 'bg-blue-600/15 text-blue-400 font-medium border border-blue-500/30' : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-[#111b33]' }}">
                        {{ $item['label'] }}
                    </a>
                @endforeach
            </nav>

            <div class="p-4 border-t border-slate-200 dark:border-[#1a2747] text-xs space-y-2">
                <div class="flex items-center justify-between">
                    <span class="text-slate-400">Theme</span>
                    <button @click="darkMode = !darkMode; localStorage.setItem('nexus_theme', darkMode ? 'dark' : 'light')"
                            class="px-2.5 py-1 rounded bg-slate-200 dark:bg-[#111b33] text-slate-700 dark:text-slate-300">
                        <span x-text="darkMode ? 'Dark Navy' : 'Light'"></span>
                    </button>
                </div>
                @auth
                    <form method="POST" action="{{ route('logout') }}">
                        @csrf
                        <button type="submit" class="w-full text-left text-rose-400 hover:text-rose-300 py-1">Sign Out ({{ auth()->user()->name }})</button>
                    </form>
                @endauth
            </div>
        </aside>

        <!-- Main Content -->
        <div class="flex-1 flex flex-col min-w-0">
            <!-- Top Mode Banner -->
            <header class="h-14 px-6 border-b border-slate-200 dark:border-[#1a2747] bg-white dark:bg-[#0b1222] flex items-center justify-between">
                <div class="flex items-center gap-3">
                    <span class="px-2.5 py-1 rounded-full text-xs font-semibold uppercase tracking-wide {{ $isSimulated ? 'bg-amber-500/15 text-amber-400 border border-amber-500/30' : 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/30' }}">
                        {{ strtoupper($tradingMode) }} MODE {{ $isSimulated ? '(SIMULATED — NO REAL FUNDS)' : '(LIVE)' }}
                    </span>
                </div>
                <div class="text-xs text-slate-400 font-mono">
                    UTC {{ now()->utc()->format('Y-m-d H:i') }}
                </div>
            </header>

            <main class="flex-1 p-6 overflow-y-auto">
                {{ $slot }}
            </main>
        </div>
    </div>

    @livewireScripts
</body>
</html>
