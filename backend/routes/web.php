<?php

use App\Livewire\AiIntelligenceCenter;
use App\Livewire\AutonomousTradingCenter;
use App\Livewire\BacktestingLab;
use App\Livewire\EconomicCalendar;
use App\Livewire\ForexTerminal;
use App\Livewire\MatchIntelligence;
use App\Livewire\NexusAlphaCenter;
use App\Livewire\Overview;
use App\Livewire\RiskManagementCenter;
use App\Livewire\Settings;
use App\Livewire\SportsHub;
use App\Livewire\StrategyManagement;
use App\Livewire\TradingTerminal;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Auth;
use Illuminate\Support\Facades\Route;

Route::get('/login', fn () => view('auth.login'))->name('login')->middleware('guest');

Route::post('/login', function (Request $request) {
    $credentials = $request->validate([
        'email' => ['required', 'email'],
        'password' => ['required', 'string'],
    ]);

    if (Auth::attempt($credentials, $request->boolean('remember'))) {
        $request->session()->regenerate();
        return redirect()->intended(route('dashboard.overview'));
    }

    return back()->withErrors(['email' => 'Invalid credentials.'])->onlyInput('email');
})->name('login.attempt')->middleware('guest');

Route::post('/logout', function (Request $request) {
    Auth::logout();
    $request->session()->invalidate();
    $request->session()->regenerateToken();
    return redirect()->route('login');
})->name('logout')->middleware('auth');

Route::middleware(['auth'])->group(function () {
    Route::get('/', Overview::class)->name('dashboard.overview');
    Route::get('/terminal', TradingTerminal::class)->name('dashboard.terminal');
    Route::get('/forex', ForexTerminal::class)->name('dashboard.forex');
    Route::get('/economic-calendar', EconomicCalendar::class)->name('dashboard.economic-calendar');
    Route::get('/nexus-alpha', NexusAlphaCenter::class)->name('dashboard.nexus-alpha');
    Route::get('/sports', SportsHub::class)->name('dashboard.sports');
    Route::get('/sports/match/{fixtureUid?}', MatchIntelligence::class)->name('dashboard.sports.match');
    Route::get('/autonomous', AutonomousTradingCenter::class)->name('dashboard.autonomous');
    Route::get('/ai-center', AiIntelligenceCenter::class)->name('dashboard.ai-center');
    Route::get('/strategies', StrategyManagement::class)->name('dashboard.strategies');
    Route::get('/backtesting', BacktestingLab::class)->name('dashboard.backtesting');
    Route::get('/risk', RiskManagementCenter::class)->name('dashboard.risk');
    Route::get('/settings', Settings::class)->middleware('role:admin')->name('dashboard.settings');
});
