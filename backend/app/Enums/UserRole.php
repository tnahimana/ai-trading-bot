<?php

namespace App\Enums;

enum UserRole: string
{
    case ADMIN = 'admin';
    case TRADER = 'trader';
    case VIEWER = 'viewer';

    public function canManageRiskOrCredentials(): bool
    {
        return $this === self::ADMIN;
    }

    public function canManageStrategies(): bool
    {
        return in_array($this, [self::ADMIN, self::TRADER], true);
    }
}
