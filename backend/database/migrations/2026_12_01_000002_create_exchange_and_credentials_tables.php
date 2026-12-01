<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('exchange_accounts', function (Blueprint $table) {
            $table->id();
            $table->foreignId('user_id')->constrained()->cascadeOnDelete();
            $table->string('exchange', 32)->default('binance');
            $table->string('environment', 16)->default('testnet'); // paper | testnet | live
            $table->string('label', 100);
            $table->boolean('is_active')->default(true);
            $table->boolean('spot_enabled')->default(true);
            $table->boolean('withdrawals_disabled_verified')->default(false);
            $table->timestamp('last_synced_at')->nullable();
            $table->timestamps();

            $table->index(['exchange', 'environment', 'is_active']);
        });

        Schema::create('api_credentials', function (Blueprint $table) {
            $table->id();
            $table->foreignId('exchange_account_id')->constrained()->cascadeOnDelete();
            $table->text('encrypted_api_key');
            $table->text('encrypted_api_secret');
            $table->string('key_fingerprint', 64);
            $table->string('encryption_version', 16)->default('aes-256-gcm');
            $table->json('permissions_snapshot')->nullable();
            $table->boolean('is_revoked')->default(false);
            $table->timestamp('rotated_at')->nullable();
            $table->timestamps();

            $table->unique(['exchange_account_id', 'key_fingerprint']);
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('api_credentials');
        Schema::dropIfExists('exchange_accounts');
    }
};
