<?php

namespace App\Console\Commands;

use App\Services\Sports\SportsSettlementService;
use Illuminate\Console\Command;

class SettleSportsBetsCommand extends Command
{
    protected $signature = 'sports:settle';

    protected $description = 'Settle finished sports predictions and virtual paper bets';

    public function handle(SportsSettlementService $settlementService): int
    {
        $summary = $settlementService->settleFinishedFixtures();

        $this->info(sprintf(
            'Sports settlement complete: %d predictions settled, %d virtual bets settled.',
            $summary['predictions_settled'],
            $summary['bets_settled']
        ));

        return self::SUCCESS;
    }
}
