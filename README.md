# market-agent-lab

A local, always-on market-research agent. It pulls price history (yfinance),
computes technical metrics, screens the Dow 30 + S&P 500 and top ETFs, fetches
recent news via RSS, and asks a local **Ollama** model to write a report to
`reports/latest.md`. Every run also stores its metrics in a local SQLite
database so you can look back at historical data.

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
4. **Run the interactive menu** and pick a mode:
   ```sh
   uv run python main.py
   ```
   - `1` — run once now
   - `2` — run continuously (choose 15m, 30m, 1h, or 4h)
   - `3` — custom ticker scan (e.g. `AAPL, TSLA`)
   - `4` — exit
   - `5` — AI portfolio analysis (per-holding outlooks, P/L, trends, and concentration risks)
   After choosing a mode, select an Ollama model for the session (Enter keeps
   the `.env` default). Presets include `gemma4:e2b`, `gemma4:e4b`, and
   `FableForge-AI/nexus-finance:latest`; models must already be installed.
   Portfolio mode scans only your holdings, displays the generated report, and
   saves it to `reports/latest.md` with metrics recorded in SQLite.
5. **Or skip the menu** for a one-shot run:
   ```sh
   RUN_ONCE=true uv run python main.py
   ```
   Ollama will start automatically in the background if it is not already
   running.
6. **Open the report** at `reports/latest.md`.

## What the app does
- **Interactive menu** — choose run mode and interval at startup.
- **Custom ticker scans** — analyze just one or a few tickers (comma-separated)
  to save time and cost.
- **Auto-start Ollama** — checks `/api/tags` and runs `ollama serve` if needed.
- **Progress bars** — shows a live bar while downloading price history.
- **SQLite storage** — every run is stored in `data/market_agent.db` with
  per-ticker metrics and the report path.
- **RSS news** — recent headlines for portfolio + watchlist + top opportunities
  are fed into the prompt as context.
- **Raw numbers in report** — every report starts with a `Raw technical metrics`
  section, followed by the LLM-written analysis.

## Configure
All settings are environment variables in `.env` (full list + defaults in
`.env.example`). The ones you'll most likely touch:
- `OLLAMA_MODEL` — defaults to `gemma4:e2b`; also supports `gemma4:e4b`,
  `FableForge-AI/nexus-finance:latest`, or any exact installed Ollama tag.
  Set `OLLAMA_MODEL=FableForge-AI/nexus-finance:latest` in `.env` to use your
  finance model by default, including non-interactive `RUN_ONCE=true` runs.
- `OLLAMA_NUM_PREDICT` — maximum generated tokens per response (default `4096`).
- `OLLAMA_HOST` — target another machine, e.g. `http://192.168.1.50:11434`.
- `SCAN_INTERVAL_HOURS` — default hours between cycles in continuous mode.
- `RUN_ONCE` — `true` to run a single cycle and exit (skips the menu).
- `SCAN_SP500` — set `false` for much faster cycles (skips the full S&P 500).
- `RSS_ARTICLES_LIMIT` — headlines per ticker (default `5`).
- `RSS_BLACKLIST` — comma-separated phrases to drop from news (e.g.
  `seeking alpha, the motley fool`).

## Your data files
`portfolio.json` and `watchlist.json` are edited by hand and are git-ignored
(they hold personal data). Start from the `*.example` templates:
- `portfolio.json` — list of `{ "ticker", "shares", "average_cost" }`.
- `watchlist.json` — list of ticker strings.

## Data storage
Every run writes to `data/market_agent.db`:
- `runs` table — timestamp, mode, and report path.
- `metrics` table — one JSON row per ticker per run.

You can query it directly with any SQLite tool, or extend `src/storage.py`.

## Get reports from a remote machine
Reports land in `reports/` (`latest.md` is always newest):
```sh
scp user@host:/path/to/market-agent-lab/reports/latest.md .
```

## Develop
- Run tests (offline, no network/Ollama): `uv run pytest`
- Architecture, module map, and contribution conventions: see `AGENTS.md`.
