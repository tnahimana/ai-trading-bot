<?php

namespace App\Services;

use Illuminate\Http\Client\Response;
use Illuminate\Support\Facades\Http;

class AiEngineClient
{
    private string $baseUrl;
    private string $token;
    private string $hmacSecret;

    public function __construct()
    {
        $this->baseUrl = rtrim((string) config('services.ai_engine.url', 'http://127.0.0.1:8001'), '/');
        $this->token = (string) config('services.ai_engine.token', '');
        $this->hmacSecret = (string) config('services.ai_engine.hmac_secret', '');
    }

    public function health(): array
    {
        $response = Http::timeout(5)->get("{$this->baseUrl}/health");
        $response->throw();

        return $response->json();
    }

    public function status(): array
    {
        $response = $this->signedRequest('GET', '/internal/v1/status');
        $response->throw();

        return $response->json();
    }

    private function signedRequest(string $method, string $path, array $payload = []): Response
    {
        $body = empty($payload) ? '' : json_encode($payload, JSON_THROW_ON_ERROR);
        $signature = hash_hmac('sha256', $body, $this->hmacSecret);

        return Http::timeout(10)
            ->withHeaders([
                'X-Internal-Token' => $this->token,
                'X-Internal-Signature' => $signature,
                'Accept' => 'application/json',
            ])
            ->send($method, "{$this->baseUrl}{$path}", empty($payload) ? [] : ['json' => $payload]);
    }
}
