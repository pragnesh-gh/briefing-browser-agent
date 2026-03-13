# AGENT NOTES

This is the short version of `intro_project.md`.

Read this first when you need to change the project quickly.

## What This Project Does

This project has two jobs:

1. Daily briefing pipeline
   - fetch EUR/INR exchange rate
   - fetch AI news from RSS
   - summarize with Ollama
   - format the briefing
   - save files
   - send to Telegram
2. Browser task runner
   - opens Chromium
   - runs Browser Use with cloud or local models
   - prints the result in the CLI

## Main Entry Point

`cli.py`

Important commands:

- `python cli.py run`
- `python cli.py run --dry-run`
- `python cli.py run --task currency`
- `python cli.py run --task news`
- `python cli.py run --task "browser:<goal>"`
- `python cli.py schedule`
- `python cli.py status`

## Files That Matter Most

- `config.yaml`: main runtime behavior
- `.env`: secrets
- `cli.py`: command routing
- `src/fetchers/currency.py`: exchange-rate fetch
- `src/fetchers/news.py`: RSS fetch and dedupe
- `src/llm.py`: summarize + format with Ollama
- `src/output.py`: save JSON, Markdown, history
- `src/telegram_sender.py`: Telegram send
- `src/scheduler.py`: APScheduler cron job
- `src/agent.py`: browser strategies and fallbacks
- `src/extractors.py`: fast selector-only browser shortcuts

## Fast Mental Model

Daily run:

`cli.py -> currency fetch -> news fetch -> summarize -> format -> save -> Telegram`

Browser run:

`cli.py -> src/agent.py -> strategy dispatcher -> provider/fallback -> result`

## Current Browser Strategies

- `cloud`: Gemini first, local DOM fallback
- `grok`: Grok first, local DOM fallback
- `local`: optional quick-extract, then local DOM, then local vision
- `vision`: local vision only

## Important Gotchas

1. `src/config.py` caches `config.yaml` in memory.
   - If the process is already running, config edits are not auto-reloaded.

2. `cli.py --strategy` changes the in-memory config for that process.

3. `src/output.py` writes dates using UTC.
   - This can differ from the scheduler timezone in `config.yaml`.

4. `config.yaml` currently has `skip_quick_extract: true`.
   - So quick-extract is disabled by default even though the project still supports it.

5. Telegram output uses Markdown parse mode.
   - Broken Markdown in generated text can break message formatting.

## When To Edit Which File

- new data source: add fetcher and wire it into `cli.py`
- new prompt or briefing format: `src/llm.py`
- new output file shape: `src/output.py`
- Telegram behavior: `src/telegram_sender.py`
- scheduler behavior: `src/scheduler.py`
- browser provider or fallback: `src/agent.py`
- deterministic browser extraction: `src/extractors.py`
- default behavior only: `config.yaml`

## Smoke Tests

Run these after changes:

1. `python cli.py status`
2. `python cli.py run --task currency`
3. `python cli.py run --task news`
4. `python cli.py run --dry-run`
5. `python cli.py run --task "browser:go to reuters.com and return the top headline"`

## Related Docs

- `intro_project.md`: full file-by-file handoff
- `first_principles_pipeline.md`: simple explanation of the whole system
- `README.md`: end-user setup and usage
- `ARCHITECTURE_DECISIONS.md`: deeper design history
