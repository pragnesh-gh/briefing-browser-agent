# Intro Project

This file is for a coding agent that needs to work on the `daily-briefing-agent` project without re-discovering the codebase from scratch.

## Project Purpose

This is a local Python CLI app that does two main jobs:

1. Runs a daily briefing pipeline:
   - fetch EUR/INR exchange rate
   - fetch AI news from RSS feeds
   - summarize and format the briefing with Ollama
   - save results locally
   - send the briefing to Telegram
2. Runs ad hoc browser tasks through Browser Use:
   - opens a real Chromium window
   - uses either cloud LLMs or local Ollama models depending on strategy
   - returns the task result to the CLI

## What Already Exists In Markdown

The existing Markdown files are useful, but not sufficient as an implementation handoff:

- `README.md`: user-facing setup, CLI usage, high-level architecture
- `PLAN.md`: phase-by-phase build checklist and intended milestones
- `ARCHITECTURE_DECISIONS.md`: rationale behind major technical choices

What those files do not fully provide:

- exact file responsibilities
- current runtime flow from code
- current config defaults as actually implemented
- code/doc mismatches
- safe places to change behavior

This file fills that gap.

## Top-Level Layout

Project root contents:

- `cli.py`: only executable entry point
- `config.yaml`: primary runtime config
- `.env`: local secrets, loaded at startup
- `.env.example`: template for required env vars
- `requirements.txt`: Python dependencies
- `README.md`: end-user overview
- `PLAN.md`: build plan and progress history
- `ARCHITECTURE_DECISIONS.md`: architectural rationale
- `scripts/start_ollama.ps1`: starts Ollama with VRAM-saving env vars
- `results/`: generated outputs from successful runs
- `src/`: all implementation code

## Entry Point And Control Flow

`cli.py` is the only real starting point.

Important behavior in `cli.py`:

- loads `.env` immediately via `load_dotenv()`
- configures logging once
- adds project root to `sys.path` so `src/...` imports work
- imports config lazily through `src.config.get_config`

CLI commands:

- `python cli.py run`
- `python cli.py run --task currency`
- `python cli.py run --task news`
- `python cli.py run --task "browser:<goal>"`
- `python cli.py schedule`
- `python cli.py status`

### Full Daily Pipeline Flow

When `python cli.py run` or `python cli.py run --task all` is executed:

1. `cli.py::_run_pipeline()`
2. `src.fetchers.currency.fetch_currency()`
3. `src.fetchers.news.fetch_news()`
4. `src.llm.summarize_news()`
5. `src.llm.format_briefing()`
6. `src.output.save_results()`
7. `src.telegram_sender.send_briefing()`

If `--dry-run` is passed:

- steps 6 and 7 are skipped
- briefing text is printed to console instead

### Browser Task Flow

When `python cli.py run --task "browser:<goal>"` is executed:

1. `cli.py` extracts the browser goal string
2. optional `--strategy` override mutates the in-memory config cache
3. `src.agent.run_browser_task(goal)` is called
4. `src.agent` dispatches by `browser.strategy`

Current strategies:

- `cloud`: Gemini first, local DOM fallback
- `grok`: xAI Grok first, local DOM fallback
- `local`: optional quick-extract, then local DOM, then local vision
- `vision`: local vision only

## Source File Guide

### `cli.py`

Role:

- command routing
- console output
- calling the pipeline or browser task
- scheduling
- status output

Change here when:

- adding a new CLI command
- adding a new top-level task mode
- changing command-line flags

Do not put heavy business logic here unless it is truly CLI-specific.

### `src/config.py`

Role:

- reads `config.yaml`
- caches the parsed config in module-global `_config`

Important behavior:

- config is loaded once per process
- `cli.py` relies on this cache and mutates it in memory for `--strategy`

Implication:

- if you edit `config.yaml` while the process is already running, the process will not auto-reload it
- scheduler runs in one process, so config changes after startup will not be picked up unless restarted

### `src/fetchers/currency.py`

Role:

- fetches exchange rate data

Behavior:

- primary source: jsDelivr currency JSON
- fallback source: `open.er-api.com`
- returns dict with `base`, `target`, `rate`, `timestamp`
- raises `RuntimeError` if both sources fail

Change here when:

- changing currency providers
- adding retry/backoff
- supporting more metadata

### `src/fetchers/news.py`

Role:

- pulls RSS feeds
- deduplicates similar titles

Behavior:

- uses `feedparser`
- accepts sources from config, otherwise falls back to `DEFAULT_SOURCES`
- limits per source by `max_per_source`
- deduplication is a simple title word-overlap heuristic

Returned item schema:

- `title`
- `url`
- `source`
- `published`
- `summary`

Change here when:

- adding more feeds
- changing ranking or dedup logic
- normalizing feed summaries

### `src/llm.py`

Role:

- wraps Ollama through LangChain
- summarizes news
- formats the final Telegram briefing

Behavior:

- `_get_llm(vision=False)` selects `ollama.text_model`
- `_get_llm(vision=True)` selects `ollama.vision_model`
- summarization and formatting both fall back to simple non-LLM output on failure

Important implementation detail:

- `temperature` is hardcoded to `0.3` here
- browser-local Ollama settings are separate and live in `src/agent.py`

Change here when:

- editing prompts
- changing fallback text behavior
- changing how the daily briefing uses Ollama

### `src/output.py`

Role:

- writes run results to disk
- reads last run from history

Files written:

- `results/YYYY-MM-DD.json`
- `results/YYYY-MM-DD.md`
- `results/history.json`

Behavior:

- date string is based on `datetime.now(timezone.utc)`, not the schedule timezone
- history is append-only
- corrupted `history.json` is silently treated as empty

Important implication:

- runs are grouped by UTC date, not by India time or local machine time

### `src/telegram_sender.py`

Role:

- sends the final briefing to Telegram

Behavior:

- reads `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` directly from env
- splits messages at Telegram's 4096-character limit
- uses Markdown parse mode
- logs chunk failures but does not raise per chunk

Change here when:

- changing Telegram formatting mode
- adding retries or alerting
- sending attachments or richer message types

### `src/scheduler.py`

Role:

- runs the daily pipeline on a cron schedule via APScheduler

Behavior:

- blocking scheduler
- timezone-aware cron trigger
- graceful shutdown on Ctrl+C

Change here when:

- adding non-blocking/background scheduling
- adding startup catch-up runs
- integrating Windows Task Scheduler

### `src/agent.py`

Role:

- orchestrates browser tasks
- defines strategy behavior
- configures Browser Use and its LLMs

Main internal functions:

- `_make_profile()`: browser profile shared across strategies
- `_run_cloud()`: Gemini execution
- `_run_grok()`: xAI Grok execution
- `_run_local()`: Ollama execution for DOM or vision
- `_try_quick_extract()`: selector-based shortcut
- `_run()`: strategy dispatcher and fallback chain
- `run_browser_task()`: sync wrapper for CLI use

Important behavior:

- browser profile enables default extensions for cookie handling
- video recording only works when not headless
- `cloud` and `grok` fall back only to local DOM, not local vision
- `vision` strategy is local-only legacy behavior

Change here when:

- adding a provider
- changing fallback order
- tuning Browser Use parameters
- changing recording/headless/demo defaults

### `src/extractors.py`

Role:

- fast Playwright-only extraction for known patterns

Pattern classes:

- `video_search`
- `google_search`
- `headline_extract`

Behavior:

- opens Chromium via Playwright directly
- bypasses Browser Use and any LLM
- returns `None` if no pattern matches or extraction fails

Change here when:

- adding more deterministic extraction patterns
- improving regex task classification
- changing selector logic for Google/news sites

### `scripts/start_ollama.ps1`

Role:

- starts Ollama with environment variables intended to reduce VRAM usage

Important behavior:

- assumes Ollama is installed at `C:\Users\ppk_2\AppData\Local\Programs\Ollama\ollama.exe`
- runs `ollama serve` in the current shell session

If this machine path changes, this script breaks.

## Config And Secrets

### `config.yaml`

This is the main behavior switchboard.

Main sections:

- `ollama`
- `telegram`
- `schedule`
- `currency`
- `news`
- `browser`

Most changes should start here before changing code.

### `.env`

Expected values:

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`
- `GOOGLE_API_KEY` for `cloud`
- `XAI_API_KEY` for `grok`

The browser agent can still run in `local` or `vision` mode without cloud keys.

## Current Runtime Defaults From Code

These are the defaults currently enforced by code/config, not just documentation:

- daily schedule: `07:00` in `Asia/Kolkata`
- currency pair: `EUR` to `INR`
- news sources: TechCrunch AI, The Verge AI, VentureBeat AI
- browser strategy: `cloud`
- browser visibility: `headless: false`, `demo_mode: true`
- browser local timeout: `180` seconds
- browser cloud timeout: `240` seconds
- browser quick-extract skip: `true`

That last setting matters:

- despite the README describing quick-extract as part of local strategy, the current config disables it by default
- quick-extract only runs in `local` strategy and only when `skip_quick_extract: false`

## Generated Artifacts

Generated files under `results/` are runtime outputs, not source of truth.

Observed files:

- `results/2026-02-28.json`
- `results/2026-02-28.md`
- `results/history.json`

Notes:

- top-level `.gitignore` excludes generated result Markdown/JSON files
- browser recordings go to `results/recordings/` only when enabled
- `history.json` can contain duplicate same-day entries because each successful run appends a new item

## External Dependencies By Responsibility

Key packages from `requirements.txt`:

- `click`: CLI
- `python-dotenv`: env loading
- `pyyaml`: config loading
- `requests`: currency API calls
- `feedparser`: RSS parsing
- `python-telegram-bot`: Telegram delivery
- `APScheduler`: scheduling
- `langchain`, `langchain-ollama`, `langchain-core`: daily briefing LLM work
- `browser-use`: browser agent framework
- `playwright`: browser automation and quick-extract

## Important Code/Doc Mismatches

These are worth knowing before making changes:

1. README says local strategy includes quick-extract by default.
   Actual code/config: `skip_quick_extract: true`, so it is off unless config is changed.

2. Some docs describe earlier strategy names like `dom_first` or `dom_only`.
   Actual CLI choices are:
   - `cloud`
   - `grok`
   - `local`
   - `vision`

3. `README.md` presents user-facing architecture clearly, but the implementation detail that config is cached globally is only visible in code.

4. Output dates are written using UTC in `src/output.py`, which may not match the schedule timezone described in docs.

## Safe Modification Guide

If you need to change common behaviors, start here:

- add a new briefing data source: `src/fetchers/...`, then wire it into `cli.py::_run_pipeline()`
- change briefing wording or structure: `src/llm.py`
- change save format or metadata: `src/output.py`
- change Telegram delivery behavior: `src/telegram_sender.py`
- change daily schedule semantics: `src/scheduler.py` and `config.yaml`
- add a browser provider or new fallback: `src/agent.py`
- add deterministic browser shortcuts: `src/extractors.py`
- change defaults without code edits: `config.yaml`

## Likely Risks When Editing

1. Config caching can hide changes during a long-running process.
2. Browser Use APIs are provider-specific; import paths in `src/agent.py` are a likely break point if dependencies change.
3. Telegram uses Markdown parse mode, so generated text can break formatting if prompts produce malformed Markdown.
4. Quick-extract relies on brittle external selectors and Google page structure.
5. Output date handling may create "wrong day" files if the run happens near a UTC date boundary.

## Recommended Smoke Tests After Changes

Use these in increasing order of cost:

1. `python cli.py status`
2. `python cli.py run --task currency`
3. `python cli.py run --task news`
4. `python cli.py run --dry-run`
5. `python cli.py run --task "browser:go to reuters.com and return the top headline"`

For browser work, also verify:

- correct strategy is printed
- Chromium actually opens when expected
- fallback behavior is sensible when cloud keys are missing

## Files A Coding Agent Should Read First

For most tasks, read in this order:

1. `intro_project.md`
2. `config.yaml`
3. `cli.py`
4. the specific `src/...` file tied to the requested behavior
5. `README.md` or `ARCHITECTURE_DECISIONS.md` only if more context is needed

## Bottom Line

This project is small, centralized, and easy to modify once the entry points are clear:

- `cli.py` controls execution
- `config.yaml` controls most behavior
- `src/` files are cleanly separated by responsibility
- browser automation logic is isolated in `src/agent.py` and `src/extractors.py`
- the daily briefing pipeline is linear and easy to trace

If another coding agent needs to make a change, it should first decide whether the change is:

- config-only
- daily pipeline logic
- browser strategy logic
- output/delivery logic

That decision will usually identify the correct file immediately.
