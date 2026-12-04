<?php

namespace App\Services;

use App\Models\User;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Str;

class PositionTerminationService
{
    public function __construct(private readonly CredentialVault $vault) {}

    /**
     * Manually terminate an open position in paper or testnet mode.
     *
     * @return array{ok: bool, message: string}
     */
    public function terminate(int $positionId, User $operator): array
    {
        $position = DB::table('positions')
            ->join('trading_pairs', 'positions.trading_pair_id', '=', 'trading_pairs.id')
            ->where('positions.id', $positionId)
            ->where('positions.status', 'open')
            ->select('positions.*', 'trading_pairs.symbol')
            ->first();

        if (! $position) {
            return ['ok' => false, 'message' => 'Open position not found or already closed.'];
        }

        if ($position->trading_mode === 'live') {
            return ['ok' => false, 'message' => 'Manual live termination requires explicit live unlock.'];
        }

        $now = now();
        $idempotencyKey = (string) Str::uuid();
        $qty = (string) $position->quantity;
        $entryPrice = (string) $position->entry_price;

        if ($position->trading_mode === 'testnet') {
            $cred = DB::table('api_credentials')
                ->where('exchange_account_id', $position->exchange_account_id)
                ->where('is_revoked', false)
                ->first();

            if (! $cred) {
                return ['ok' => false, 'message' => 'No active Testnet credentials found for this account.'];
            }

            $baseUrl = rtrim((string) config('services.ai_engine.url', 'http://127.0.0.1:8001'), '/');
            $token = (string) config('services.ai_engine.token', '');

            $response = Http::timeout(20)
                ->withHeaders(['X-Internal-Token' => $token, 'Accept' => 'application/json'])
                ->post("{$baseUrl}/internal/v1/execution/testnet-close", [
                    'idempotency_key' => $idempotencyKey,
                    'symbol' => $position->symbol,
                    'quantity' => (string) $position->quantity,
                    'api_key' => $this->vault->decrypt($cred->encrypted_api_key),
                    'api_secret' => $this->vault->decrypt($cred->encrypted_api_secret),
                ]);

            if (! $response->successful() || ! ($response->json('closed') ?? false)) {
                $reason = $response->json('reason') ?? ('HTTP ' . $response->status());
                return ['ok' => false, 'message' => "Testnet close failed: {$reason}"];
            }

            $exitPrice = number_format((float) $response->json('avg_fill_price'), 8, '.', '');
            $filledQty = number_format((float) $response->json('filled_qty'), 8, '.', '');
            $exchangeOrderId = (string) $response->json('exchange_order_id');
            $clientOrderId = (string) $response->json('client_order_id');
        } else {
            $latestCandle = DB::table('market_candles')
                ->where('trading_pair_id', $position->trading_pair_id)
                ->orderByDesc('open_time')
                ->first();

            $refPrice = $latestCandle ? (string) $latestCandle->close : (string) $position->current_price;
            $exitPrice = bcmul($refPrice, '0.9995', 8); // 5 bps simulated exit slippage
            $filledQty = number_format((float) $qty, 8, '.', '');
            $exchangeOrderId = 'paper-close-' . substr($idempotencyKey, 0, 10);
            $clientOrderId = $idempotencyKey;
        }

        $grossPnl = bcmul(bcsub($exitPrice, $entryPrice, 8), $filledQty, 8);
        $exitFee = bcmul(bcmul($exitPrice, $filledQty, 8), '0.001', 8);
        $entryFees = number_format((float) ($position->fees_paid ?? 0), 8, '.', '');
        $totalFees = bcadd($entryFees, $exitFee, 8);
        $netPnl = bcsub($grossPnl, $totalFees, 8);
        $costBasis = bcmul($entryPrice, $filledQty, 8);
        $returnPct = bccomp($costBasis, '0', 8) > 0
            ? bcmul(bcdiv($netPnl, $costBasis, 8), '100', 4)
            : '0.0000';

        DB::transaction(static function () use (
            $position, $operator, $now, $clientOrderId, $exchangeOrderId,
            $filledQty, $exitPrice, $entryPrice, $grossPnl, $exitFee, $totalFees, $netPnl, $returnPct
        ) {
            DB::table('trade_orders')->insert([
                'client_order_id' => $clientOrderId,
                'exchange_order_id' => $exchangeOrderId,
                'exchange_account_id' => $position->exchange_account_id,
                'trading_pair_id' => $position->trading_pair_id,
                'trading_mode' => $position->trading_mode,
                'side' => 'SELL',
                'order_type' => 'MARKET',
                'status' => 'filled',
                'requested_qty' => $filledQty,
                'filled_qty' => $filledQty,
                'avg_fill_price' => $exitPrice,
                'total_fee' => $exitFee,
                'submitted_at' => $now,
                'reconciled_at' => $now,
                'created_at' => $now,
                'updated_at' => $now,
            ]);

            DB::table('positions')->where('id', $position->id)->update([
                'status' => 'closed',
                'current_price' => $exitPrice,
                'realized_pnl' => $netPnl,
                'unrealized_pnl' => '0',
                'fees_paid' => (string) round($totalFees, 8),
                'closed_at' => $now,
                'updated_at' => $now,
            ]);

            DB::table('trades')->insert([
                'position_id' => $position->id,
                'trading_pair_id' => $position->trading_pair_id,
                'strategy_id' => $position->strategy_id,
                'trading_mode' => $position->trading_mode,
                'entry_price' => (string) $entryPrice,
                'exit_price' => (string) $exitPrice,
                'quantity' => (string) $filledQty,
                'gross_pnl' => (string) round($grossPnl, 8),
                'total_fees' => (string) round($totalFees, 8),
                'net_pnl' => (string) round($netPnl, 8),
                'return_pct' => (string) round($returnPct, 4),
                'exit_reason' => 'manual_terminate',
                'opened_at' => $position->opened_at,
                'closed_at' => $now,
                'created_at' => $now,
                'updated_at' => $now,
            ]);

            DB::table('audit_logs')->insert([
                'user_id' => $operator->id,
                'action' => 'position.terminated_manually',
                'target_type' => 'positions',
                'target_id' => $position->id,
                'new_values' => json_encode(['exit_price' => $exitPrice, 'net_pnl' => round($netPnl, 4)]),
                'created_at' => $now,
            ]);
        });

        $pnlFormatted = number_format($netPnl, 2);
        return [
            'ok' => true,
            'message' => "Closed {$position->symbol} ({$filledQty}) @ \${$exitPrice} | Net PnL: \${$pnlFormatted}",
        ];
    }
}
