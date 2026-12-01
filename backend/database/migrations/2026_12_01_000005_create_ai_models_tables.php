<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('ai_models', function (Blueprint $table) {
            $table->id();
            $table->string('name', 128)->unique();
            $table->string('algorithm', 64); // logistic_regression, xgboost, lightgbm, random_forest, lstm, ensemble
            $table->string('target_definition', 255);
            $table->string('status', 32)->default('candidate'); // candidate, shadow, champion, retired
            $table->timestamps();
        });

        Schema::create('model_versions', function (Blueprint $table) {
            $table->id();
            $table->foreignId('ai_model_id')->constrained()->cascadeOnDelete();
            $table->string('version_tag', 64);
            $table->string('mlflow_run_id', 128)->nullable();
            $table->string('artifact_path', 512)->nullable();
            $table->json('features');
            $table->json('hyperparameters');
            $table->json('calibration_metrics')->nullable();
            $table->boolean('is_approved_for_prod')->default(false);
            $table->foreignId('approved_by')->nullable()->constrained('users')->nullOnDelete();
            $table->timestamp('approved_at')->nullable();
            $table->timestamps();

            $table->unique(['ai_model_id', 'version_tag']);
        });

        Schema::create('model_training_runs', function (Blueprint $table) {
            $table->id();
            $table->foreignId('ai_model_id')->constrained()->cascadeOnDelete();
            $table->foreignId('model_version_id')->nullable()->constrained()->nullOnDelete();
            $table->string('status', 32)->default('queued'); // queued, running, completed, failed, rejected
            $table->timestamp('train_start')->nullable();
            $table->timestamp('train_end')->nullable();
            $table->timestamp('validation_start')->nullable();
            $table->timestamp('validation_end')->nullable();
            $table->decimal('oos_sharpe', 10, 4)->nullable();
            $table->decimal('oos_roc_auc', 8, 6)->nullable();
            $table->decimal('brier_score', 8, 6)->nullable();
            $table->json('metrics_payload')->nullable();
            $table->text('error_message')->nullable();
            $table->timestamps();
        });

        Schema::create('model_predictions', function (Blueprint $table) {
            $table->id();
            $table->foreignId('model_version_id')->constrained()->cascadeOnDelete();
            $table->foreignId('trading_pair_id')->constrained()->cascadeOnDelete();
            $table->string('timeframe', 16);
            $table->decimal('prob_positive_net_return', 8, 6);
            $table->decimal('prob_negative_return', 8, 6);
            $table->decimal('expected_return', 12, 6);
            $table->decimal('expected_volatility', 12, 6);
            $table->decimal('confidence', 8, 6);
            $table->decimal('downside_risk', 12, 6);
            $table->json('feature_importance')->nullable();
            $table->timestamp('predicted_at');

            $table->index(['trading_pair_id', 'predicted_at']);
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('model_predictions');
        Schema::dropIfExists('model_training_runs');
        Schema::dropIfExists('model_versions');
        Schema::dropIfExists('ai_models');
    }
};
