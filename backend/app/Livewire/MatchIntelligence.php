<?php

namespace App\Livewire;

use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;
use Livewire\Attributes\Layout;
use Livewire\Attributes\Title;
use Livewire\Component;

#[Layout('components.layouts.app')]
#[Title('Match Intelligence — NEXUS BET AI')]
class MatchIntelligence extends Component
{
    public ?string $fixtureUid = null;

    public function mount(?string $fixtureUid = null): void
    {
        $this->fixtureUid = $fixtureUid;
    }

    public function render()
    {
        $fixture = null;
        if (Schema::hasTable('sports_fixtures')) {
            $fixture = $this->fixtureUid
                ? DB::table('sports_fixtures')->where('fixture_uid', $this->fixtureUid)->first()
                : DB::table('sports_fixtures')->orderBy('kickoff_utc')->first();
        }

        $prediction = ($fixture && Schema::hasTable('sports_predictions'))
            ? DB::table('sports_predictions')->where('fixture_uid', $fixture->fixture_uid)->orderByDesc('version')->first()
            : null;

        $odds = ($fixture && Schema::hasTable('sports_odds'))
            ? DB::table('sports_odds')->where('fixture_uid', $fixture->fixture_uid)->get()
            : collect();

        return view('livewire.match-intelligence', [
            'fixture' => $fixture,
            'prediction' => $prediction,
            'odds' => $odds,
        ]);
    }
}
