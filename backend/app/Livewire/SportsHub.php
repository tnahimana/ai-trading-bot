<?php

namespace App\Livewire;

use App\Enums\UserRole;
use App\Services\CredentialVault;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;
use Livewire\Attributes\Layout;
use Livewire\Attributes\Title;
use Livewire\Component;

#[Layout('components.layouts.app')]
#[Title('NEXUS BET AI — Sports Intelligence')]
class SportsHub extends Component
{
    public string $activeTab = 'overview';
    public string $statusMessage = '';
    public float $accLeg1Odds = 1.85;
    public float $accLeg1Prob = 0.58;
    public float $accLeg2Odds = 2.10;
    public float $accLeg2Prob = 0.50;
    public float $accStake = 10.00;
    public bool $accSameMatch = false;
    public string $sportsDataApiKey = '';
    public string $sportsOddsApiKey = '';

    public function setTab(string $tab): void
    {
        $this->activeTab = $tab;
    }

    public function toggleCompetition(string $code): void
    {
        $user = auth()->user();
        if (! $user || ! $user->hasRole(UserRole::ADMIN, UserRole::TRADER)) {
            abort(403, 'Unauthorized to manage sports competitions.');
        }

        if (! Schema::hasTable('sports_competitions')) {
            return;
        }

        $comp = DB::table('sports_competitions')->where('code', $code)->first();
        if (! $comp) {
            return;
        }
        $next = ! (bool) $comp->is_enabled;
        DB::table('sports_competitions')->where('code', $code)->update([
            'is_enabled' => $next,
            'updated_at' => now(),
        ]);

        DB::table('audit_logs')->insert([
            'user_id' => $user->id,
            'action' => 'sports_competition.toggled',
            'target_type' => 'sports_competitions',
            'target_id' => $comp->id,
            'ip_address' => request()->ip(),
            'new_values' => json_encode(['code' => $code, 'is_enabled' => $next]),
            'created_at' => now(),
        ]);

        $this->statusMessage = "{$comp->name} " . ($next ? 'enabled' : 'disabled') . '.';
    }

    public function saveProviderKeys(CredentialVault $vault): void
    {
        $user = auth()->user();
        if (! $user || ! $user->hasRole(UserRole::ADMIN)) {
            abort(403, 'Only administrators can configure sports provider API keys.');
        }

        $now = now();
        if (trim($this->sportsDataApiKey) !== '') {
            DB::table('bot_settings')->updateOrInsert(
                ['setting_key' => 'sports_data_api_key_encrypted'],
                ['setting_value' => $vault->encrypt($this->sportsDataApiKey), 'is_sensitive' => true, 'updated_at' => $now]
            );
            if (Schema::hasTable('sports_data_providers')) {
                DB::table('sports_data_providers')->where('code', 'football_data_org')->update(['status' => 'configured', 'updated_at' => $now]);
            }
        }
        if (trim($this->sportsOddsApiKey) !== '') {
            DB::table('bot_settings')->updateOrInsert(
                ['setting_key' => 'sports_odds_api_key_encrypted'],
                ['setting_value' => $vault->encrypt($this->sportsOddsApiKey), 'is_sensitive' => true, 'updated_at' => $now]
            );
            if (Schema::hasTable('sports_data_providers')) {
                DB::table('sports_data_providers')->where('code', 'the_odds_api')->update(['status' => 'configured', 'updated_at' => $now]);
            }
        }

        $this->sportsDataApiKey = '';
        $this->sportsOddsApiKey = '';
        $this->statusMessage = 'Sports provider API keys encrypted and stored securely.';
    }

    public function render()
    {
        $realMoneyLocked = (DB::table('bot_settings')->where('setting_key', 'sports_real_money_betting_enabled')->value('setting_value') ?? 'false') === 'false';
        $timezone = DB::table('bot_settings')->where('setting_key', 'sports_prediction_timezone')->value('setting_value') ?? 'Africa/Kigali';

        $fixtures = Schema::hasTable('sports_fixtures') ? DB::table('sports_fixtures')->orderBy('kickoff_utc')->limit(25)->get() : collect();
        $predictions = Schema::hasTable('sports_predictions')
            ? DB::table('sports_predictions')
                ->leftJoin('sports_fixtures', 'sports_predictions.fixture_uid', '=', 'sports_fixtures.fixture_uid')
                ->select('sports_predictions.*', 'sports_fixtures.home_team', 'sports_fixtures.away_team', 'sports_fixtures.kickoff_utc')
                ->orderByDesc('sports_predictions.id')
                ->limit(25)
                ->get()
            : collect();
        $competitions = Schema::hasTable('sports_competitions') ? DB::table('sports_competitions')->orderBy('id')->get() : collect();
        $providers = Schema::hasTable('sports_data_providers') ? DB::table('sports_data_providers')->orderBy('id')->get() : collect();
        $models = Schema::hasTable('sports_ai_models') ? DB::table('sports_ai_models')->orderBy('id')->get() : collect();
        $agentLogs = Schema::hasTable('sports_agent_logs') ? DB::table('sports_agent_logs')->orderByDesc('id')->limit(15)->get() : collect();
        $bankroll = Schema::hasTable('sports_virtual_bankrolls') ? DB::table('sports_virtual_bankrolls')->first() : null;
        $virtualBets = Schema::hasTable('sports_virtual_bets') ? DB::table('sports_virtual_bets')->orderByDesc('id')->limit(15)->get() : collect();
        $odds = Schema::hasTable('sports_odds') ? DB::table('sports_odds')->orderByDesc('captured_utc')->limit(20)->get() : collect();

        $combinedOdds = round(max(1.01, $this->accLeg1Odds) * max(1.01, $this->accLeg2Odds), 4);
        $rawJoint = max(0.01, min(0.99, $this->accLeg1Prob)) * max(0.01, min(0.99, $this->accLeg2Prob));
        $corrPenalty = $this->accSameMatch ? 0.15 : 0.0;
        $jointProb = round($rawJoint * (1.0 - $corrPenalty), 4);
        $accEv = round(($jointProb * $combinedOdds) - 1.0, 4);

        return view('livewire.sports-hub', [
            'realMoneyLocked' => $realMoneyLocked,
            'timezone' => $timezone,
            'fixtures' => $fixtures,
            'predictions' => $predictions,
            'competitions' => $competitions,
            'providers' => $providers,
            'models' => $models,
            'agentLogs' => $agentLogs,
            'bankroll' => $bankroll,
            'virtualBets' => $virtualBets,
            'odds' => $odds,
            'combinedOdds' => $combinedOdds,
            'jointProb' => $jointProb,
            'accEv' => $accEv,
            'potentialPayout' => round($this->accStake * $combinedOdds, 2),
        ]);
    }
}
