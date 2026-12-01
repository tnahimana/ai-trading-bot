<?php

namespace App\Services;

use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Facades\Log;
use Illuminate\Support\Facades\Mail;

class NotificationService
{
    public function dispatch(
        string $dedupKey,
        string $channel,
        string $eventType,
        string $title,
        string $body,
        ?string $emailRecipient = null
    ): bool {
        $exists = DB::table('notifications')->where('dedup_key', $dedupKey)->exists();
        if ($exists) {
            return false; // Prevent duplicate notifications
        }

        $now = now();
        $id = DB::table('notifications')->insertGetId([
            'dedup_key' => $dedupKey,
            'channel' => $channel,
            'event_type' => $eventType,
            'title' => $title,
            'body' => $body,
            'status' => 'pending',
            'created_at' => $now,
            'updated_at' => $now,
        ]);

        try {
            if ($channel === 'telegram') {
                $this->sendTelegram($title, $body);
            } elseif ($channel === 'email' && $emailRecipient) {
                Mail::raw($body, static function ($message) use ($emailRecipient, $title) {
                    $message->to($emailRecipient)->subject("[Nexus AI Trader] {$title}");
                });
            }

            DB::table('notifications')->where('id', $id)->update([
                'status' => 'sent',
                'sent_at' => now(),
                'updated_at' => now(),
            ]);

            return true;
        } catch (\Throwable $e) {
            Log::error('Notification dispatch failed', [
                'channel' => $channel,
                'event_type' => $eventType,
                'error' => $e->getMessage(),
            ]);

            DB::table('notifications')->where('id', $id)->update([
                'status' => 'failed',
                'updated_at' => now(),
            ]);

            return false;
        }
    }

    private function sendTelegram(string $title, string $body): void
    {
        $token = config('services.telegram.bot_token');
        $chatId = config('services.telegram.chat_id');

        if (! $token || ! $chatId) {
            return;
        }

        Http::timeout(5)->post("https://api.telegram.org/bot{$token}/sendMessage", [
            'chat_id' => $chatId,
            'text' => "*{$title}*\n{$body}",
            'parse_mode' => 'Markdown',
        ])->throw();
    }
}
