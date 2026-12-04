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
<body class="bg-[#060b16] text-slate-100 min-h-screen flex items-center justify-center p-4">
    <div class="w-full max-w-md p-6 rounded-2xl bg-[#0b1222] border border-[#1a2747] space-y-6">
        <div>
            <h1 class="text-xl font-bold tracking-tight">NEXUS AI TRADER</h1>
            <p class="text-xs text-slate-400 mt-1">Institutional Spot Trading Management Plane</p>
        </div>

        @if ($errors->any())
            <div class="p-3 rounded-lg bg-rose-500/15 border border-rose-500/30 text-rose-400 text-xs">
                {{ $errors->first() }}
            </div>
        @endif

        <form method="POST" action="{{ route('login.attempt') }}" class="space-y-4">
            @csrf
            <div>
                <label class="block text-xs text-slate-400 mb-1">Email</label>
                <input type="email" name="email" value="{{ old('email') }}" required autofocus
                       class="w-full rounded-lg bg-[#111b33] border border-[#1a2747] px-3 py-2 text-sm">
            </div>
            <div>
                <label class="block text-xs text-slate-400 mb-1">Password</label>
                <input type="password" name="password" required
                       class="w-full rounded-lg bg-[#111b33] border border-[#1a2747] px-3 py-2 text-sm">
            </div>
            <button type="submit" class="w-full py-2.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-sm font-semibold">
                Sign In
            </button>
        </form>
    </div>
</body>
</html>
