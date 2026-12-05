<?php

namespace App\Livewire;

use App\Enums\UserRole;
use Carbon\Carbon;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;
use Livewire\Attributes\Layout;
use Livewire\Attributes\Title;
use Livewire\Component;

#[Layout('components.layouts.app')]
#[Title('Forex Trading Terminal')]
class ForexTerminal extends Component
{
    public string $statusMessage = '';
    public string $selectedSymbol = 'EUR/USD';

    public function selectPair(string $symbol): void
    {
        $this->selectedSymbol = $symbol;
    }

    public function toggleForexTrading(): void
    {
        $user = auth()->user();
        if (! $user || ! $user->hasRole(UserRole::ADMIN, UserRole::TRADER)) {
            abort(403, 'Unauthorized to control Forex trading.');
        }

        $current = DB::table('bot_settings')
            ->where('setting_key', 'forex_trading_enabled')
            ->value('setting_value') ?? 'true';
        $next = $current === 'true' ? 'false' : 'true';
        $now = now();

        DB::table('bot_settings')->updateOrInsert(
            ['setting_key' => 'forex_trading_enabled'],
            ['setting_value' => $next, 'updated_at' => $now]
        );

        if (Schema::hasTable('trading_markets')) {
            DB::table('trading_markets')
                ->where('code', 'forex')
                ->update(['is_enabled' => $next === 'true', 'updated_at' => $now]);
        }

        DB::table('audit_logs')->insert([
            'user_id' => $user->id,
            'action' => 'forex_trading.toggled',
            'target_type' => 'bot_settings',
            'ip_address' => request()->ip(),
            'old_values' => json_encode(['forex_trading_enabled' => $current]),
            'new_values' => json_encode(['forex_trading_enabled' => $next]),
            'created_at' => $now,
        ]);

        $this->statusMessage = $next === 'true'
            ? 'Forex paper trading enabled.'
            : 'Forex paper trading paused (open positions remain monitored).';
    }

    private function resolveSessionStatus(): array
    {
        $nowUtc = Carbon::now('UTC');
        $dow = (int) $nowUtc->dayOfWeekIso; // 1=Mon .. 7=Sun
        $hourUtc = (int) $nowUtc->hour;

        if ($dow === 6 || ($dow === 5 && $hourUtc >= 22) || ($dow === 7 && $hourUtc < 22)) {
            return ['session' => 'Weekend Closed', 'liquidity' => 'closed', 'tradable' => false];
        }

        $londonHour = (int) $nowUtc->copy()->setTimezone('Europe/London')->hour;
        $nyHour = (int) $nowUtc->copy()->setTimezone('America/New_York')->hour;
        $tokyoHour = (int) $nowUtc->copy()->setTimezone('Asia/Tokyo')->hour;

        $londonOpen = $londonHour >= 8 && $londonHour < 17;
        $nyOpen = $nyHour >= 8 && $nyHour < 17;
        $tokyoOpen = $tokyoHour >= 9 && $tokyoHour < 18;

        if ($nyHour === 17) {
            return ['session' => 'Rollover Window', 'liquidity' => 'illiquid', 'tradable' => false];
        }
        if ($londonOpen && $nyOpen) {
            return ['session' => 'London / NY Overlap', 'liquidity' => 'high', 'tradable' => true];
        }
        if ($londonOpen) {
            return ['session' => 'London Session', 'liquidity' => 'high', 'tradable' => true];
        }
        if ($nyOpen) {
            return ['session' => 'New York Session', 'liquidity' => 'high', 'tradable' => true];
        }
        if ($tokyoOpen) {
            return ['session' => 'Tokyo Session', 'liquidity' => 'medium', 'tradable' => true];
        }

        return ['session' => 'Sydney Session', 'liquidity' => 'low', 'tradable' => true];
    }

    public function render()
    {
        $forexEnabled = (DB::table('bot_settings')->where('setting_key', 'forex_trading_enabled')->value('setting_value') ?? 'true') === 'true';
        $forexMode = DB::table('bot_settings')->where('setting_key', 'forex_trading_mode')->value('setting_value') ?? 'paper';
        $liveEnabled = (DB::table('bot_settings')->where('setting_key', 'forex_live_trading_enabled')->value('setting_value') ?? 'false') === 'true';

        $account = Schema::hasTable('paper_trading_accounts')
            ? DB::table('paper_trading_accounts')->where('market_code', 'forex')->first()
            : null;

        $instruments = Schema::hasTable('trading_instruments')
            ? DB::table('trading_instruments')->where('market_code', 'forex')->where('is_active', true)->orderBy('symbol')->get()
            : collect();

        $selectedInstrument = $instruments->firstWhere('symbol', $this->selectedSymbol) ?? $instruments->first();

        $strengths = Schema::hasTable('currency_exposures')
            ? DB::table('currency_exposures')->orderByDesc('strength_score')->get()
            : collect();

        $upcomingEvents = Schema::hasTable('economic_events')
            ? DB::table('economic_events')
                ->where('scheduled_utc', '>=', now()->subHours(1))
                ->orderBy('scheduled_utc')
                ->limit(6)
                ->get()
            : collect();

        return view('livewire.forex-terminal', [
            'forexEnabled' => $forexEnabled,
            'forexMode' => $forexMode,
            'liveEnabled' => $liveEnabled,
            'account' => $account,
            'instruments' => $instruments,
            'selectedInstrument' => $selectedInstrument,
            'strengths' => $strengths,
            'upcomingEvents' => $upcomingEvents,
            'sessionStatus' => $this->resolveSessionStatus(),
        ]);
    }
}
