<?php

namespace App\Events;

use Illuminate\Broadcasting\PrivateChannel;
use Illuminate\Contracts\Broadcasting\ShouldBroadcast;
use Illuminate\Foundation\Events\Dispatchable;
use Illuminate\Queue\SerializesModels;

class OrderStatusUpdated implements ShouldBroadcast
{
    use Dispatchable, SerializesModels;

    public function __construct(
        public readonly string $clientOrderId,
        public readonly string $symbol,
        public readonly string $status,
        public readonly string $filledQty,
    ) {}

    public function broadcastOn(): array
    {
        return [new PrivateChannel('nexus.orders')];
    }
}
