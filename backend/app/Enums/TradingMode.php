<?php

namespace App\Enums;

enum TradingMode: string
{
    case BACKTESTING = 'backtesting';
    case PAPER = 'paper';
    case TESTNET = 'testnet';
    case LIVE = 'live';

    public function isSimulated(): bool
    {
        return match ($this) {
            self::BACKTESTING, self::PAPER, self::TESTNET => true,
            self::LIVE => false,
        };
    }
}
