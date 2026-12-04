<?php

namespace App\Livewire;

use App\Enums\UserRole;
use App\Events\RiskAlertTriggered;
use Illuminate\Support\Facades\DB;
use Livewire\Attributes\Layout;
use Livewire\Attributes\Title;
use Livewire\Component;

#[Layout('components.layouts.app')]
#[Title('Risk Management Center')]
class RiskManagementCenter extends Component
{
    public string $riskPerTradePct = '1.00';
    public string $maxDailyLossPct = '3.00';
    public string $maxWeeklyLossPct = '7.00';
    public string $maxPortfolioDrawdownPct = '10.00';
    public int $maxSimultaneousPositions = 3;
    public string $maxAssetAllocationPct = '25.00';
    public string $minRewardToRiskRatio = '1.50';
    public int $consecutiveLossLimit = 3;
    public int $cooldownMinutes = 120;
    public string $statusMessage = '';
    public bool $statusError = false;

    public function mount(): void
    {
        $risk = DB::table('risk_settings')->where('is_active', true)->first();
        if ($risk) {
            $this->riskPerTradePct = (string) $risk->risk_per_trade_pct;
            $this->maxDailyLossPct = (string) $risk->max_daily_loss_pct;
            $this->maxWeeklyLossPct = (string) $risk->max_weekly_loss_pct;
            $this->maxPortfolioDrawdownPct = (string) $risk->max_portfolio_drawdown_pct;
            $this->maxSimultaneousPositions = (int) $risk->max_simultaneous_positions;
            $this->maxAssetAllocationPct = (string) $risk->max_asset_allocation_pct;
            $this->minRewardToRiskRatio = (string) $risk->min_reward_to_risk_ratio;
            $this->consecutiveLossLimit = (int) $risk->consecutive_loss_limit;
            $this->cooldownMinutes = (int) $risk->cooldown_minutes;
        }
    }

    public function saveRiskPolicy(): void
    {
        $user = auth()->user();
        if (! $user || ! $user->hasRole(UserRole::ADMIN, UserRole::TRADER)) {
            abort(403, 'Unauthorized to update risk policy.');
        }

        $this->validate([
            'riskPerTradePct' => 'required|numeric|min:0.1|max:5',
            'maxDailyLossPct' => 'required|numeric|min:0.5|max:15',
            'maxWeeklyLossPct' => 'required|numeric|min:1|max:25',
            'maxPortfolioDrawdownPct' => 'required|numeric|min:2|max:30',
            'maxSimultaneousPositions' => 'required|integer|min:1|max:10',
            'maxAssetAllocationPct' => 'required|numeric|min:5|max:50',
            'minRewardToRiskRatio' => 'required|numeric|min:1|max:5',
            'consecutiveLossLimit' => 'required|integer|min:1|max:10',
            'cooldownMinutes' => 'required|integer|min:5|max:1440',
        ]);

        $risk = DB::table('risk_settings')->where('is_active', true)->first();
        if (! $risk) {
            return;
        }

        $now = now();
        $newValues = [
            'risk_per_trade_pct' => (float) $this->riskPerTradePct,
            'max_daily_loss_pct' => (float) $this->maxDailyLossPct,
            'max_weekly_loss_pct' => (float) $this->maxWeeklyLossPct,
            'max_portfolio_drawdown_pct' => (float) $this->maxPortfolioDrawdownPct,
            'max_simultaneous_positions' => $this->maxSimultaneousPositions,
            'max_asset_allocation_pct' => (float) $this->maxAssetAllocationPct,
            'min_reward_to_risk_ratio' => (float) $this->minRewardToRiskRatio,
            'consecutive_loss_limit' => $this->consecutiveLossLimit,
            'cooldown_minutes' => $this->cooldownMinutes,
            'updated_at' => $now,
        ];

        DB::table('risk_settings')->where('id', $risk->id)->update($newValues);

        DB::table('audit_logs')->insert([
            'user_id' => $user->id,
            'action' => 'risk_policy.updated',
            'target_type' => 'risk_settings',
            'target_id' => $risk->id,
            'ip_address' => request()->ip(),
            'old_values' => json_encode([
                'risk_per_trade_pct' => (float) $risk->risk_per_trade_pct,
                'max_daily_loss_pct' => (float) $risk->max_daily_loss_pct,
                'max_portfolio_drawdown_pct' => (float) $risk->max_portfolio_drawdown_pct,
                'max_simultaneous_positions' => (int) $risk->max_simultaneous_positions,
            ]),
            'new_values' => json_encode($newValues),
            'created_at' => $now,
        ]);

        $this->statusError = false;
        $this->statusMessage = 'Risk policy updated and logged.';
    }

    public function toggleEmergencyStop(): void
    {
        $user = auth()->user();
        if (! $user || ! $user->hasRole(UserRole::ADMIN, UserRole::TRADER)) {
            abort(403, 'Unauthorized to trigger emergency stop.');
        }

        $risk = DB::table('risk_settings')->where('is_active', true)->first();
        if (! $risk) {
            return;
        }

        $newState = ! (bool) $risk->emergency_stop_active;
        $now = now();
        DB::table('risk_settings')->where('id', $risk->id)->update([
            'emergency_stop_active' => $newState,
            'updated_at' => $now,
        ]);

        $tradingMode = DB::table('bot_settings')->where('setting_key', 'trading_mode')->value('setting_value') ?? 'paper';

        DB::table('risk_events')->insert([
            'event_type' => 'emergency_stop',
            'severity' => $newState ? 'critical' : 'info',
            'trading_mode' => $tradingMode,
            'message' => $newState ? 'Emergency stop activated by operator.' : 'Emergency stop cleared by operator.',
            'occurred_at' => $now,
        ]);

        DB::table('audit_logs')->insert([
            'user_id' => $user->id,
            'action' => 'risk.emergency_stop',
            'target_type' => 'risk_settings',
            'target_id' => $risk->id,
            'ip_address' => request()->ip(),
            'old_values' => json_encode(['emergency_stop_active' => (bool) $risk->emergency_stop_active]),
            'new_values' => json_encode(['emergency_stop_active' => $newState]),
            'created_at' => $now,
        ]);

        event(new RiskAlertTriggered(
            'emergency_stop',
            $newState ? 'critical' : 'info',
            $newState ? 'Emergency stop activated.' : 'Emergency stop cleared.'
        ));

        $this->statusError = $newState;
        $this->statusMessage = $newState ? 'Emergency stop activated — all new entries halted.' : 'Emergency stop cleared.';
    }

    public function render()
    {
        $tradingMode = DB::table('bot_settings')->where('setting_key', 'trading_mode')->value('setting_value') ?? 'paper';
        $riskSettings = DB::table('risk_settings')->where('is_active', true)->first();
        $riskEvents = DB::table('risk_events')
            ->where('trading_mode', $tradingMode)
            ->orderByDesc('occurred_at')
            ->limit(25)
            ->get();

        $openPositionsCount = DB::table('positions')
            ->where('trading_mode', $tradingMode)
            ->where('status', 'open')
            ->count();

        $dailyPnl = (float) DB::table('trades')
            ->where('trading_mode', $tradingMode)
            ->where('closed_at', '>=', now()->utc()->startOfDay())
            ->sum('net_pnl');

        $weeklyPnl = (float) DB::table('trades')
            ->where('trading_mode', $tradingMode)
            ->where('closed_at', '>=', now()->utc()->subDays(7))
            ->sum('net_pnl');

        $recentClosed = DB::table('trades')
            ->where('trading_mode', $tradingMode)
            ->orderByDesc('closed_at')
            ->limit(20)
            ->pluck('net_pnl');

        $consecLosses = 0;
        foreach ($recentClosed as $pnl) {
            if ((float) $pnl <= 0.0) {
                $consecLosses++;
            } else {
                break;
            }
        }

        return view('livewire.risk-management-center', [
            'tradingMode' => $tradingMode,
            'riskSettings' => $riskSettings,
            'riskEvents' => $riskEvents,
            'openPositionsCount' => $openPositionsCount,
            'dailyPnl' => $dailyPnl,
            'weeklyPnl' => $weeklyPnl,
            'consecLosses' => $consecLosses,
        ]);
    }
}
