# market-agent-lab

A local, always-on market-research agent. It pulls price history (yfinance),
computes technical metrics, screens the Dow 30 + S&P 500 and top ETFs, then asks
a local **Ollama** model to write a report to `reports/latest.md`.

> Educational research only — **not financial advice**.

## Quick start
1. **Install prerequisites**
   - [uv](https://docs.astral.sh/uv/): `curl -LsSf https://astral.sh/uv/install.sh | sh`
   - [Ollama](https://ollama.com/), then pull a model: `ollama pull gemma4:e2b`
2. **Install dependencies**: `uv sync`
3. **Create your config + data files** (copy the templates, then edit):
   ```sh
   cp .env.example .env
   cp portfolio.json.example portfolio.json
   cp watchlist.json.example watchlist.json
   ```
4. **Make sure Ollama is running** (`ollama serve` if it isn't already).
5. **Do one test run**, then open `reports/latest.md`:
   ```sh
   RUN_ONCE=true uv run python main.py
   ```
6. **Run it continuously** when you're happy (Ctrl+C to stop):
   ```sh
   uv run python main.py
   ```

## Configure
All settings are environment variables in `.env` (full list + defaults in
`.env.example`). The ones you'll most likely touch:
- `OLLAMA_MODEL` — `gemma4:e2b` (lighter) or `gemma4:e4b` (stronger reasoning).
- `OLLAMA_HOST` — target another machine, e.g. `http://192.168.1.50:11434`.
- `SCAN_INTERVAL_HOURS` — hours between cycles in continuous mode (default `4`).
- `RUN_ONCE` — `true` to run a single cycle and exit.
- `SCAN_SP500` — set `false` for much faster cycles (skips the full S&P 500).

## Your data files
`portfolio.json` and `watchlist.json` are edited by hand and are git-ignored
(they hold personal data). Start from the `*.example` templates:
- `portfolio.json` — list of `{ "ticker", "shares", "average_cost" }`.
- `watchlist.json` — list of ticker strings.

## Get reports from a remote machine
Reports land in `reports/` (`latest.md` is always newest):
```sh
scp user@host:/path/to/market-agent-lab/reports/latest.md .
```

## Develop
- Run tests (offline, no network/Ollama): `uv run pytest`
- Architecture, module map, and contribution conventions: see `AGENTS.md`.
