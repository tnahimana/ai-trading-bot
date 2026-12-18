<?php

namespace App\Console\Commands;

use Illuminate\Console\Command;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

class PruneSignalRejectionsCommand extends Command
{
    protected $signature = 'trading:prune-rejections {--days=14 : Number of days of signal rejections to retain}';

    protected $description = 'Prune old signal_rejections telemetry rows to prevent database bloat';

    public function handle(): int
    {
        if (! Schema::hasTable('signal_rejections')) {
            $this->info('signal_rejections table does not exist; nothing to prune.');
            return self::SUCCESS;
        }

        $days = max(1, (int) $this->option('days'));
        $cutoff = now()->subDays($days);

        $deleted = DB::table('signal_rejections')
            ->where('created_at', '<', $cutoff)
            ->delete();

        $this->info("Pruned {$deleted} signal_rejections rows older than {$days} days (before {$cutoff->toDateTimeString()}).");

        return self::SUCCESS;
    }
}
