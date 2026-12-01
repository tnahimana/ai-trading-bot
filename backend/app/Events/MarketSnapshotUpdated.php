<?php

namespace App\Events;

use Illuminate\Broadcasting\Channel;
use Illuminate\Contracts\Broadcasting\ShouldBroadcast;
use Illuminate\Foundation\Events\Dispatchable;
use Illuminate\Queue\SerializesModels;

class MarketSnapshotUpdated implements ShouldBroadcast
{
    use Dispatchable, SerializesModels;

    public function __construct(
        public readonly string $symbol,
        public readonly string $lastPrice,
        public readonly string $spreadBps,
        public readonly string $capturedAt,
    ) {}

    public function broadcastOn(): array
    {
        return [new Channel('nexus.market')];
    }
}
