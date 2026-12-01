<?php

namespace App\Services;

use RuntimeException;

class CredentialVault
{
    private const CIPHER = 'aes-256-gcm';

    public function encrypt(string $plaintext, string $aad = 'nexus-api-credential'): string
    {
        $key = $this->resolveKey();
        $iv = random_bytes(openssl_cipher_iv_length(self::CIPHER));
        $tag = '';

        $ciphertext = openssl_encrypt(
            $plaintext,
            self::CIPHER,
            $key,
            OPENSSL_RAW_DATA,
            $iv,
            $tag,
            $aad
        );

        if ($ciphertext === false || strlen($tag) !== 16) {
            throw new RuntimeException('AES-256-GCM encryption failed.');
        }

        return base64_encode($iv . $tag . $ciphertext);
    }

    public function decrypt(string $encodedPayload, string $aad = 'nexus-api-credential'): string
    {
        $key = $this->resolveKey();
        $raw = base64_decode($encodedPayload, true);

        if ($raw === false || strlen($raw) < 29) {
            throw new RuntimeException('Malformed encrypted credential payload.');
        }

        $ivLen = openssl_cipher_iv_length(self::CIPHER);
        $iv = substr($raw, 0, $ivLen);
        $tag = substr($raw, $ivLen, 16);
        $ciphertext = substr($raw, $ivLen + 16);

        $plaintext = openssl_decrypt(
            $ciphertext,
            self::CIPHER,
            $key,
            OPENSSL_RAW_DATA,
            $iv,
            $tag,
            $aad
        );

        if ($plaintext === false) {
            throw new RuntimeException('Credential decryption or authentication tag verification failed.');
        }

        return $plaintext;
    }

    public function fingerprint(string $apiKey): string
    {
        return hash('sha256', $apiKey);
    }

    public function mask(string $apiKey): string
    {
        $len = strlen($apiKey);
        if ($len <= 8) {
            return str_repeat('*', $len);
        }

        return substr($apiKey, 0, 4) . str_repeat('*', $len - 8) . substr($apiKey, -4);
    }

    private function resolveKey(): string
    {
        $configured = (string) env('CREDENTIAL_ENCRYPTION_KEY', '');
        if ($configured !== '') {
            $decoded = base64_decode(str_replace('base64:', '', $configured), true);
            if ($decoded !== false && strlen($decoded) === 32) {
                return $decoded;
            }
        }

        $appKey = (string) config('app.key', '');
        if (str_starts_with($appKey, 'base64:')) {
            $decoded = base64_decode(substr($appKey, 7), true);
            if ($decoded !== false && strlen($decoded) === 32) {
                return $decoded;
            }
        }

        throw new RuntimeException('Valid 32-byte AES-256 encryption key is not configured.');
    }
}
