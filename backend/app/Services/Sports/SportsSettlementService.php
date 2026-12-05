<?php

namespace App\Services\Sports;

use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

class SportsSettlementService
{
    /**
     * Settle active predictions and pending virtual bets for finished fixtures.
     *
     * @return array{predictions_settled: int, bets_settled: int}
     */
    public function settleFinishedFixtures(): array
    {
        if (
            ! Schema::hasTable('sports_fixtures')
            || ! Schema::hasTable('sports_results')
            || ! Schema::hasTable('sports_predictions')
        ) {
            return ['predictions_settled' => 0, 'bets_settled' => 0];
        }

        $now = now();
        $predictionsSettled = 0;
        $betsSettled = 0;

        $finishedResults = DB::table('sports_results')
            ->join('sports_fixtures', 'sports_results.fixture_uid', '=', 'sports_fixtures.fixture_uid')
            ->where('sports_fixtures.status', 'finished')
            ->whereNotNull('sports_results.home_goals')
            ->whereNotNull('sports_results.away_goals')
            ->select(
                'sports_results.fixture_uid',
                'sports_results.home_goals',
                'sports_results.away_goals'
            )
            ->get()
            ->keyBy('fixture_uid');

        if ($finishedResults->isNotEmpty()) {
            $activePredictions = DB::table('sports_predictions')
                ->where('status', 'active')
                ->whereIn('fixture_uid', $finishedResults->keys()->all())
                ->get();

            foreach ($activePredictions as $prediction) {
                $result = $finishedResults->get($prediction->fixture_uid);
                if (! $result) {
                    continue;
                }

                $won = $this->evaluatePredictionOutcome(
                    (string) $prediction->market_code,
                    (string) $prediction->predicted_outcome,
                    (int) $result->home_goals,
                    (int) $result->away_goals
                );

                if ($won === null) {
                    continue;
                }

                $actualBinary = $won ? 1.0 : 0.0;
                $prob = max(0.0001, min(0.9999, (float) $prediction->model_probability));
                $brier = round(($prob - $actualBinary) ** 2, 6);
                $odds = (float) ($prediction->bookmaker_odds ?? $prediction->fair_odds ?? 1.0);
                $simNetPnl = $won ? round(10.0 * max(0.0, $odds - 1.0), 2) : -10.00;

                if (Schema::hasTable('sports_prediction_results')) {
                    DB::table('sports_prediction_results')->updateOrInsert(
                        ['prediction_uid' => $prediction->prediction_uid],
                        [
                            'settlement_status' => $won ? 'won' : 'lost',
                            'brier_score' => $brier,
                            'simulated_net_pnl' => $simNetPnl,
                            'settled_at_utc' => $now,
                            'updated_at' => $now,
                            'created_at' => $now,
                        ]
                    );
                }

                DB::table('sports_predictions')
                    ->where('id', $prediction->id)
                    ->update([
                        'status' => 'settled',
                        'updated_at' => $now,
                    ]);

                $predictionsSettled++;
            }
        }

        if (Schema::hasTable('sports_virtual_bets') && Schema::hasTable('sports_virtual_bankrolls')) {
            $pendingBets = DB::table('sports_virtual_bets')
                ->where('status', 'pending')
                ->get();

            foreach ($pendingBets as $bet) {
                $predResult = Schema::hasTable('sports_prediction_results')
                    ? DB::table('sports_prediction_results')->where('prediction_uid', $bet->prediction_uid)->first()
                    : null;

                if (! $predResult) {
                    continue;
                }

                $status = $predResult->settlement_status;
                $stake = (float) $bet->stake;
                $odds = (float) $bet->decimal_odds;

                $netPnl = 0.0;
                $returnAmount = 0.0;
                if ($status === 'won') {
                    $returnAmount = round($stake * $odds, 2);
                    $netPnl = round($returnAmount - $stake, 2);
                } elseif ($status === 'lost') {
                    $netPnl = round(-$stake, 2);
                } elseif ($status === 'void') {
                    $returnAmount = $stake;
                    $netPnl = 0.0;
                } else {
                    continue;
                }

                DB::table('sports_virtual_bets')
                    ->where('id', $bet->id)
                    ->update([
                        'status' => $status,
                        'net_pnl' => $netPnl,
                        'updated_at' => $now,
                    ]);

                $bankroll = DB::table('sports_virtual_bankrolls')->where('id', $bet->bankroll_id)->first();
                if ($bankroll) {
                    $newBalance = round((float) $bankroll->current_balance + $returnAmount, 2);
                    $newReturns = round((float) $bankroll->total_returns + $returnAmount, 2);
                    $initial = max(1.0, (float) $bankroll->initial_balance);
                    $drawdown = $newBalance < $initial
                        ? round((($initial - $newBalance) / $initial) * 100, 2)
                        : 0.0;
                    $maxDd = max((float) $bankroll->max_drawdown_pct, $drawdown);
                    $consecutiveLosses = $status === 'lost'
                        ? ((int) $bankroll->consecutive_losses + 1)
                        : ($status === 'won' ? 0 : (int) $bankroll->consecutive_losses);

                    DB::table('sports_virtual_bankrolls')
                        ->where('id', $bankroll->id)
                        ->update([
                            'current_balance' => $newBalance,
                            'total_returns' => $newReturns,
                            'max_drawdown_pct' => $maxDd,
                            'consecutive_losses' => $consecutiveLosses,
                            'updated_at' => $now,
                        ]);
                }

                $betsSettled++;
            }
        }

        if (($predictionsSettled > 0 || $betsSettled > 0) && Schema::hasTable('sports_agent_logs')) {
            DB::table('sports_agent_logs')->insert([
                'agent_name' => 'PerformanceLearningAgent',
                'status' => 'completed',
                'message' => "Settled {$predictionsSettled} predictions and {$betsSettled} virtual bets from finished fixtures.",
                'logged_at' => $now,
                'created_at' => $now,
                'updated_at' => $now,
            ]);
        }

        return [
            'predictions_settled' => $predictionsSettled,
            'bets_settled' => $betsSettled,
        ];
    }

    public function evaluatePredictionOutcome(string $marketCode, string $predictedOutcome, int $homeGoals, int $awayGoals): ?bool
    {
        $market = strtolower(trim($marketCode));
        $outcome = strtolower(trim($predictedOutcome));
        $totalGoals = $homeGoals + $awayGoals;

        if (in_array($market, ['1x2', 'match_winner', 'h2h'], true)) {
            if (in_array($outcome, ['home', 'home_win', '1'], true)) {
                return $homeGoals > $awayGoals;
            }
            if (in_array($outcome, ['draw', 'x'], true)) {
                return $homeGoals === $awayGoals;
            }
            if (in_array($outcome, ['away', 'away_win', '2'], true)) {
                return $awayGoals > $homeGoals;
            }
        }

        if (in_array($market, ['over_under_25', 'ou_25', 'over_25', 'under_25'], true)) {
            if (str_contains($outcome, 'over')) {
                return $totalGoals >= 3;
            }
            if (str_contains($outcome, 'under')) {
                return $totalGoals <= 2;
            }
        }

        if (in_array($market, ['over_under_15', 'ou_15', 'over_15', 'under_15'], true)) {
            if (str_contains($outcome, 'over')) {
                return $totalGoals >= 2;
            }
            if (str_contains($outcome, 'under')) {
                return $totalGoals <= 1;
            }
        }

        if (in_array($market, ['over_under_35', 'ou_35', 'over_35', 'under_35'], true)) {
            if (str_contains($outcome, 'over')) {
                return $totalGoals >= 4;
            }
            if (str_contains($outcome, 'under')) {
                return $totalGoals <= 3;
            }
        }

        if (in_array($market, ['btts', 'both_teams_to_score'], true)) {
            $bothScored = $homeGoals > 0 && $awayGoals > 0;
            if (in_array($outcome, ['yes', 'btts_yes'], true)) {
                return $bothScored;
            }
            if (in_array($outcome, ['no', 'btts_no'], true)) {
                return ! $bothScored;
            }
        }

        return null;
    }
}
