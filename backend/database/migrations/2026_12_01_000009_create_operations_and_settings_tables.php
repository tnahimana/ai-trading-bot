<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('notifications', function (Blueprint $table) {
            $table->id();
            $table->string('dedup_key', 128)->unique();
            $table->string('channel', 32); // telegram, email, in_app
            $table->string('event_type', 64);
            $table->string('title', 255);
            $table->text('body');
            $table->string('status', 24)->default('pending'); // pending, sent, failed
            $table->timestamp('sent_at')->nullable();
            $table->timestamps();
        });

        Schema::create('system_logs', function (Blueprint $table) {
            $table->id();
            $table->string('service', 32); // backend, ai-engine, worker
            $table->string('level', 16);   // debug, info, warning, error, critical
            $table->string('event', 128);
            $table->text('message');
            $table->json('context')->nullable();
            $table->timestamp('logged_at');

            $table->index(['service', 'level', 'logged_at']);
        });

        Schema::create('audit_logs', function (Blueprint $table) {
            $table->id();
            $table->foreignId('user_id')->nullable()->constrained()->nullOnDelete();
            $table->string('action', 128);
            $table->string('target_type', 64)->nullable();
            $table->unsignedBigInteger('target_id')->nullable();
            $table->string('ip_address', 45)->nullable();
            $table->json('old_values')->nullable();
            $table->json('new_values')->nullable();
            $table->timestamp('created_at');

            $table->index(['action', 'created_at']);
        });

        Schema::create('bot_settings', function (Blueprint $table) {
            $table->id();
            $table->string('setting_key', 64)->unique();
            $table->string('setting_value', 512);
            $table->string('description', 255)->nullable();
            $table->boolean('is_sensitive')->default(false);
            $table->timestamps();
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('bot_settings');
        Schema::dropIfExists('audit_logs');
        Schema::dropIfExists('system_logs');
        Schema::dropIfExists('notifications');
    }
};
