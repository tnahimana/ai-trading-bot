# Sports Data Provider Comparison & Integration

Implemented `SportsDataProviderInterface` in `ai-engine/app/sports/providers.py`:
- **football-data.org v4 (`FootballDataOrgProvider`)**: Free tier (`10 req/min`), major European leagues (`EPL`, `UCL`, `PD`, `BL1`, `SA`, `FL1`, `PPL`, `DED`, `ELC`, `WC`).
- **API-Football v3 (`ApiFootballProvider`)**: Free tier (`100 req/day`), broad global/African coverage (`AFCON`, `CAFCL`, `RPL` Rwanda Premier League).
- **The Odds API v4 (`TheOddsApiProvider`)**: Free tier (`500 credits/mo`), decimal bookmaker odds comparison.
- **StatsBomb Open Data (`statsbomb_open`)**: Free open historical event/xG research data.
- **Integrity Rule**: Providers with missing API keys return `[]` cleanly without fabricating fixtures, stats, or odds.
