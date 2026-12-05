<?php

namespace App\Livewire;

use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;
use Livewire\Attributes\Layout;
use Livewire\Attributes\Title;
use Livewire\Component;

#[Layout('components.layouts.app')]
#[Title('Economic Calendar')]
class EconomicCalendar extends Component
{
    public string $impactFilter = 'all';
    public string $currencyFilter = 'all';

    public function render()
    {
        $events = collect();
        if (Schema::hasTable('economic_events')) {
            $query = DB::table('economic_events')->orderBy('scheduled_utc');
            if ($this->impactFilter !== 'all') {
                $query->where('impact', $this->impactFilter);
            }
            if ($this->currencyFilter !== 'all') {
                $query->where('currency', $this->currencyFilter);
            }
            $events = $query->limit(50)->get();
        }

        return view('livewire.economic-calendar', [
            'events' => $events,
        ]);
    }
}
