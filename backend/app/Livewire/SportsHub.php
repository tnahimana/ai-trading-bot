<?php

namespace App\Livewire;

use App\Enums\UserRole;
use App\Services\CredentialVault;
use App\Services\Sports\SportsSettlementService;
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
    public int $comboLegs = 2;
    public array $suggestedCombo = [];
    public string $sportsDataApiKey = '';
    public string $sportsOddsApiKey = '';
    public string $filterCompetition = 'all';
    public string $filterMarket = 'all';
    public string $searchTeam = '';
    public float $customFixedStake = 10.00;

    public function setTab(string $tab): void
    {
        $this->activeTab = $tab;
    }

    public function resetFilters(): void
    {
        $this->filterCompetition = 'all';
        $this->filterMarket = 'all';
        $this->searchTeam = '';
    }

    public function settleVirtualBets(SportsSettlementService $settlementService): void
    {
        $user = auth()->user();
        if (! $user || ! $user->hasRole(UserRole::ADMIN, UserRole::TRADER)) {
            abort(403, 'Unauthorized to settle sports predictions.');
        }

        $summary = $settlementService->settleFinishedFixtures();
        $this->statusMessage = "Settled {$summary['predictions_settled']} predictions and {$summary['bets_settled']} virtual bets.";
    }

    public function placeSuggestedComboVirtualBet(): void
    {
        $user = auth()->user();
        if (! $user || ! $user->hasRole(UserRole::ADMIN, UserRole::TRADER)) {
            abort(403, 'Unauthorized to place virtual combo bets.');
        }
        if (empty($this->suggestedCombo) || ! Schema::hasTable('sports_virtual_bankrolls') || ! Schema::hasTable('sports_virtual_bets')) {
            return;
        }

        $bankroll = DB::table('sports_virtual_bankrolls')->first();
        if (! $bankroll) {
            return;
        }

        $stake = max(1.0, (float) $this->accStake);
        if ((float) $bankroll->current_balance < $stake) {
            $this->statusMessage = 'Insufficient virtual bankroll balance for combo stake.';
            return;
        }

        $odds = (float) ($this->suggestedCombo['combined_odds'] ?? 1.0);
        $comboUid = 'combo-' . now()->format('YmdHis');
        $now = now();

        DB::table('sports_virtual_bets')->insert([
            'bankroll_id' => $bankroll->id,
            'prediction_uid' => $comboUid,
            'stake' => $stake,
            'decimal_odds' => $odds,
            'status' => 'pending',
            'net_pnl' => 0,
            'created_at' => $now,
            'updated_at' => $now,
        ]);

        DB::table('sports_virtual_bankrolls')->where('id', $bankroll->id)->update([
            'current_balance' => round((float) $bankroll->current_balance - $stake, 2),
            'total_staked' => round((float) $bankroll->total_staked + $stake, 2),
            'updated_at' => $now,
        ]);

        DB::table('audit_logs')->insert([
            'user_id' => $user->id,
            'action' => 'sports_virtual_combo.placed',
            'target_type' => 'sports_virtual_bets',
            'ip_address' => request()->ip(),
            'new_values' => json_encode(['prediction_uid' => $comboUid, 'stake' => $stake, 'odds' => $odds, 'legs' => count($this->suggestedCombo['legs'] ?? [])]),
            'created_at' => $now,
        ]);

        $this->statusMessage = "Virtual combo bet (\${$stake} @ {$odds}) recorded in paper bankroll.";
    }

    public function updateFixedStake(): void
    {
        $user = auth()->user();
        if (! $user || ! $user->hasRole(UserRole::ADMIN, UserRole::TRADER)) {
            abort(403, 'Unauthorized to update virtual stake.');
        }
        if (! Schema::hasTable('sports_virtual_bankrolls')) {
            return;
        }

        $stake = round(max(1.0, min(100.0, $this->customFixedStake)), 2);
        DB::table('sports_virtual_bankrolls')->update([
            'fixed_stake' => $stake,
            'updated_at' => now(),
        ]);

        $this->statusMessage = "Virtual fixed stake updated to \${$stake}.";
    }

    public function resetVirtualBankroll(): void
    {
        $user = auth()->user();
        if (! $user || ! $user->hasRole(UserRole::ADMIN)) {
            abort(403, 'Only administrators can reset the virtual bankroll.');
        }
        if (! Schema::hasTable('sports_virtual_bankrolls')) {
            return;
        }

        $bankroll = DB::table('sports_virtual_bankrolls')->first();
        if (! $bankroll) {
            return;
        }

        $now = now();
        DB::table('sports_virtual_bankrolls')->where('id', $bankroll->id)->update([
            'current_balance' => $bankroll->initial_balance,
            'total_staked' => 0,
            'total_returns' => 0,
            'max_drawdown_pct' => 0,
            'consecutive_losses' => 0,
            'updated_at' => $now,
        ]);

        DB::table('audit_logs')->insert([
            'user_id' => $user->id,
            'action' => 'sports_virtual_bankroll.reset',
            'target_type' => 'sports_virtual_bankrolls',
            'target_id' => $bankroll->id,
            'ip_address' => request()->ip(),
            'created_at' => $now,
        ]);

        $this->statusMessage = 'Virtual bankroll reset to initial paper balance.';
    }

    public function suggestComboPredictions(): void
    {
        if (! Schema::hasTable('sports_predictions') || ! Schema::hasTable('sports_fixtures')) {
            return;
        }

        $legsNeeded = max(2, min(3, $this->comboLegs));
        $candidates = DB::table('sports_predictions')
            ->join('sports_fixtures', 'sports_predictions.fixture_uid', '=', 'sports_fixtures.fixture_uid')
            ->where('sports_predictions.status', 'active')
            ->where('sports_predictions.quality_score', '>=', 55)
            ->orderByDesc('sports_predictions.model_probability')
            ->orderByDesc('sports_predictions.quality_score')
            ->select('sports_predictions.*', 'sports_fixtures.home_team', 'sports_fixtures.away_team', 'sports_fixtures.kickoff_utc')
            ->limit(30)
            ->get();

        $picked = [];
        $seenFixtures = [];
        foreach ($candidates as $cand) {
            if (in_array($cand->fixture_uid, $seenFixtures, true)) {
                continue;
            }
            $odds = (float) ($cand->bookmaker_odds ?? $cand->fair_odds);
            $prob = (float) $cand->model_probability;
            if ($odds <= 1.01 || $prob <= 0.05) {
                continue;
            }
            $seenFixtures[] = $cand->fixture_uid;
            $picked[] = [
                'fixture' => "{$cand->home_team} vs {$cand->away_team}",
                'competition' => $cand->competition_code,
                'market' => $cand->market_code,
                'outcome' => $cand->predicted_outcome,
                'probability' => round($prob * 100, 1),
                'odds' => round($odds, 2),
                'quality' => round((float) $cand->quality_score, 0),
                'raw_prob' => $prob,
            ];
            if (count($picked) >= $legsNeeded) {
                break;
            }
        }

        if (count($picked) < 2) {
            $this->suggestedCombo = [];
            $this->statusMessage = 'Insufficient qualifying independent matches (need >=2) to suggest a combo.';
            return;
        }

        $combinedOdds = 1.0;
        $jointProb = 1.0;
        foreach ($picked as $leg) {
            $combinedOdds *= $leg['odds'];
            $jointProb *= $leg['raw_prob'];
        }
        if (count($picked) >= 3) {
            $jointProb *= 0.95;
        }

        $this->accLeg1Odds = $picked[0]['odds'];
        $this->accLeg1Prob = round($picked[0]['raw_prob'], 4);
        $this->accLeg2Odds = $picked[1]['odds'];
        $this->accLeg2Prob = round($picked[1]['raw_prob'], 4);
        $this->accSameMatch = false;

        $this->suggestedCombo = [
            'legs' => $picked,
            'combined_odds' => round($combinedOdds, 2),
            'joint_prob_pct' => round($jointProb * 100, 2),
            'loss_prob_pct' => round((1.0 - $jointProb) * 100, 2),
            'virtual_payout' => round($this->accStake * $combinedOdds, 2),
        ];
        $this->statusMessage = "Generated {$legsNeeded}-leg educational combo from independent qualifying matches.";
    }

    public function placeVirtualBet(string $predictionUid): void
    {
        $user = auth()->user();
        if (! $user || ! $user->hasRole(UserRole::ADMIN, UserRole::TRADER)) {
            abort(403, 'Unauthorized to place virtual bets.');
        }
        if (! Schema::hasTable('sports_virtual_bankrolls') || ! Schema::hasTable('sports_predictions')) {
            return;
        }

        $pred = DB::table('sports_predictions')->where('prediction_uid', $predictionUid)->first();
        $bankroll = DB::table('sports_virtual_bankrolls')->first();
        if (! $pred || ! $bankroll) {
            return;
        }

        $stake = (float) $bankroll->fixed_stake;
        if ((float) $bankroll->current_balance < $stake) {
            $this->statusMessage = 'Insufficient virtual bankroll balance.';
            return;
        }

        $odds = (float) ($pred->bookmaker_odds ?? $pred->fair_odds);
        $now = now();
        DB::table('sports_virtual_bets')->insert([
            'bankroll_id' => $bankroll->id,
            'prediction_uid' => $predictionUid,
            'stake' => $stake,
            'decimal_odds' => $odds,
            'status' => 'pending',
            'net_pnl' => 0,
            'created_at' => $now,
            'updated_at' => $now,
        ]);

        DB::table('sports_virtual_bankrolls')->where('id', $bankroll->id)->update([
            'current_balance' => round((float) $bankroll->current_balance - $stake, 2),
            'total_staked' => round((float) $bankroll->total_staked + $stake, 2),
            'updated_at' => $now,
        ]);

        DB::table('audit_logs')->insert([
            'user_id' => $user->id,
            'action' => 'sports_virtual_bet.placed',
            'target_type' => 'sports_virtual_bets',
            'ip_address' => request()->ip(),
            'new_values' => json_encode(['prediction_uid' => $predictionUid, 'stake' => $stake, 'odds' => $odds]),
            'created_at' => $now,
        ]);

        $this->statusMessage = "Virtual bet (\${$stake} @ {$odds}) recorded in paper bankroll.";
    }

    public function setChampionModel(string $modelCode): void
    {
        $user = auth()->user();
        if (! $user || ! $user->hasRole(UserRole::ADMIN)) {
            abort(403, 'Only administrators can promote sports models.');
        }
        if (! Schema::hasTable('sports_ai_models')) {
            return;
        }

        $now = now();
        DB::table('sports_ai_models')->where('status', 'champion')->update(['status' => 'challenger', 'updated_at' => $now]);
        DB::table('sports_ai_models')->where('code', $modelCode)->update(['status' => 'champion', 'updated_at' => $now]);

        DB::table('audit_logs')->insert([
            'user_id' => $user->id,
            'action' => 'sports_model.promoted',
            'target_type' => 'sports_ai_models',
            'ip_address' => request()->ip(),
            'new_values' => json_encode(['champion' => $modelCode]),
            'created_at' => $now,
        ]);

        $this->statusMessage = "Model {$modelCode} promoted to champion.";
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

        $fixturesQuery = Schema::hasTable('sports_fixtures') ? DB::table('sports_fixtures')->orderBy('kickoff_utc') : null;
        if ($fixturesQuery) {
            if ($this->filterCompetition !== 'all') {
                $fixturesQuery->where('competition_code', $this->filterCompetition);
            }
            if (trim($this->searchTeam) !== '') {
                $term = '%' . trim($this->searchTeam) . '%';
                $fixturesQuery->where(function ($q) use ($term) {
                    $q->where('home_team', 'like', $term)->orWhere('away_team', 'like', $term);
                });
            }
        }
        $fixtures = $fixturesQuery ? $fixturesQuery->limit(40)->get() : collect();

        $predictionsQuery = Schema::hasTable('sports_predictions')
            ? DB::table('sports_predictions')
                ->leftJoin('sports_fixtures', 'sports_predictions.fixture_uid', '=', 'sports_fixtures.fixture_uid')
                ->select('sports_predictions.*', 'sports_fixtures.home_team', 'sports_fixtures.away_team', 'sports_fixtures.kickoff_utc')
                ->orderByDesc('sports_predictions.id')
            : null;
        if ($predictionsQuery) {
            if ($this->filterCompetition !== 'all') {
                $predictionsQuery->where('sports_predictions.competition_code', $this->filterCompetition);
            }
            if ($this->filterMarket !== 'all') {
                $predictionsQuery->where('sports_predictions.market_code', $this->filterMarket);
            }
            if (trim($this->searchTeam) !== '') {
                $term = '%' . trim($this->searchTeam) . '%';
                $predictionsQuery->where(function ($q) use ($term) {
                    $q->where('sports_fixtures.home_team', 'like', $term)->orWhere('sports_fixtures.away_team', 'like', $term);
                });
            }
        }
        $predictions = $predictionsQuery ? $predictionsQuery->limit(50)->get() : collect();

        $kigaliToday = now('Africa/Kigali')->toDateString();
        $todaysPredictions = $predictions->filter(function ($p) use ($kigaliToday) {
            if (! $p->kickoff_utc) {
                return true;
            }
            return \Carbon\Carbon::parse($p->kickoff_utc, 'UTC')->setTimezone('Africa/Kigali')->toDateString() === $kigaliToday;
        })->values();

        $valuePredictions = $predictions->filter(fn ($p) => (float) $p->expected_value > 0)->values();
        $competitions = Schema::hasTable('sports_competitions') ? DB::table('sports_competitions')->orderBy('id')->get() : collect();
        $providers = Schema::hasTable('sports_data_providers') ? DB::table('sports_data_providers')->orderBy('id')->get() : collect();
        $models = Schema::hasTable('sports_ai_models') ? DB::table('sports_ai_models')->orderBy('id')->get() : collect();
        $modelMetrics = Schema::hasTable('sports_model_metrics') ? DB::table('sports_model_metrics')->get()->keyBy('model_code') : collect();
        $agentLogs = Schema::hasTable('sports_agent_logs') ? DB::table('sports_agent_logs')->orderByDesc('id')->limit(20)->get() : collect();
        $bankroll = Schema::hasTable('sports_virtual_bankrolls') ? DB::table('sports_virtual_bankrolls')->first() : null;
        $virtualBets = Schema::hasTable('sports_virtual_bets') ? DB::table('sports_virtual_bets')->orderByDesc('id')->limit(25)->get() : collect();
        $odds = Schema::hasTable('sports_odds')
            ? DB::table('sports_odds')
                ->leftJoin('sports_fixtures', 'sports_odds.fixture_uid', '=', 'sports_fixtures.fixture_uid')
                ->select('sports_odds.*', 'sports_fixtures.home_team', 'sports_fixtures.away_team', 'sports_fixtures.competition_code')
                ->orderByDesc('sports_odds.captured_utc')
                ->limit(25)
                ->get()
            : collect();

        $settledBets = $virtualBets->whereIn('status', ['won', 'lost']);
        $wonBetsCount = $virtualBets->where('status', 'won')->count();
        $winRatePct = $settledBets->count() > 0 ? round(($wonBetsCount / $settledBets->count()) * 100, 1) : 0.0;
        $bankrollRoiPct = ($bankroll && (float) $bankroll->total_staked > 0)
            ? round((((float) $bankroll->total_returns - (float) $bankroll->total_staked) / (float) $bankroll->total_staked) * 100, 2)
            : 0.0;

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
            'todaysPredictions' => $todaysPredictions,
            'valuePredictions' => $valuePredictions,
            'kigaliToday' => $kigaliToday,
            'competitions' => $competitions,
            'providers' => $providers,
            'models' => $models,
            'modelMetrics' => $modelMetrics,
            'agentLogs' => $agentLogs,
            'bankroll' => $bankroll,
            'virtualBets' => $virtualBets,
            'winRatePct' => $winRatePct,
            'bankrollRoiPct' => $bankrollRoiPct,
            'odds' => $odds,
            'combinedOdds' => $combinedOdds,
            'jointProb' => $jointProb,
            'accEv' => $accEv,
            'potentialPayout' => round($this->accStake * $combinedOdds, 2),
        ]);
    }
}
