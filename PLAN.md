# Daily Briefing Agent -- Project Plan

> Track progress by checking off tasks as they are completed.
> Each phase should be fully working before moving to the next.

---

## Architecture Overview

```
CLI (cli.py)
    |
    |-- run (one-shot)
    '-- schedule (APScheduler -> 7AM daily)
              |
              v
        Task Runner
              |
    +---------+-----------+
    |                     |
    v                     v
Currency Fetcher     News Fetcher
(Free API)           (RSS Feeds)
    |                     |
    +---------+-----------+
              |
              v
     LLM Processing (Ollama qwen3:4b)
     - Summarise news
     - Format briefing
              |
    +---------+-----------+
    |                     |
    v                     v
Telegram Sender      Local Output
(Bot API)            (JSON + Markdown)

----------------------------------------------------
 PHASE 6+: Smart BrowserUse agent (DOM-first strategy)
 Quick-extract -> DOM-only -> Vision -> Cloud fallback
----------------------------------------------------
```

---

## Phase 1 -- Foundation & Setup

**Goal:** Working project skeleton with all connections verified.

- [x] Create and activate Python virtual environment
- [x] Install Phase 1-5 dependencies (`pip install -r requirements.txt`)
- [x] Install Playwright browsers (`playwright install chromium`)
- [x] Copy `.env.example` -> `.env` and fill in credentials
- [x] Verify Ollama is running (`ollama list` shows qwen3:4b)
- [x] Test Ollama connection via `src/llm.py`
- [x] Test Telegram bot sends a message via `src/telegram_sender.py`

**Done when:** `python cli.py status` runs without errors.

---

## Phase 2 -- Data Fetchers

**Goal:** Both data sources return clean, structured data.

### Currency
- [x] Implement `src/fetchers/currency.py`
  - Source: `https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/eur.json`
  - Returns: `{ "base": "EUR", "target": "INR", "rate": float, "timestamp": str }`
  - Add fallback source: `https://open.er-api.com/v6/latest/EUR`
- [x] Handle network errors gracefully (retry once, then fail with message)
- [x] Unit test: run fetcher, print result

### News
- [x] Implement `src/fetchers/news.py`
  - Sources (RSS): TechCrunch AI, The Verge AI, VentureBeat AI
  - Returns: list of `{ "title", "url", "source", "published", "summary" }`
  - Configurable max items per source (default: 3)
- [x] Deduplicate stories across sources by title similarity
- [x] Handle feed parse errors per-source (skip bad source, continue)
- [x] Unit test: run fetcher, print top 5 items

**Done when:** Both fetchers return data independently from the CLI.

---

## Phase 3 -- LLM Processing

**Goal:** Ollama qwen3:4b formats raw data into a readable briefing.

- [x] Implement `src/llm.py`
  - Ollama Python client wrapper (LangChain ChatOllama)
  - Configurable model (default: `qwen3:4b`)
  - Timeout + error handling
- [x] Write news summarisation prompt
- [x] Write full briefing formatter prompt
- [x] Test with real fetched data, review output quality

**Done when:** `python cli.py run --dry-run` prints formatted briefing to console.

---

## Phase 4 -- Output Layer

**Goal:** Results delivered to Telegram and saved locally.

### Telegram
- [x] Implement `src/telegram_sender.py`
  - Uses `python-telegram-bot` async API
  - Splits messages > 4096 chars (Telegram limit)
  - Handles send errors (log and continue, don't crash)
- [x] Test: send formatted briefing to your chat

### Local Files
- [x] Implement `src/output.py`
  - Save JSON: `results/YYYY-MM-DD.json`
  - Save Markdown: `results/YYYY-MM-DD.md`
  - Append to `results/history.json`
- [x] Test: verify files are created after a run

**Done when:** `python cli.py run` sends Telegram message AND creates local files.

---

## Phase 5 -- CLI & Scheduling

**Goal:** Full CLI with one-shot and scheduled modes working.

### CLI Commands
- [x] Implement `cli.py` using `click`
  - `python cli.py run` -- run all tasks immediately
  - `python cli.py run --task currency` -- run single task
  - `python cli.py run --task news`
  - `python cli.py run --dry-run` -- print to console only
  - `python cli.py schedule` -- start scheduler
  - `python cli.py schedule --time HH:MM` -- override schedule time
  - `python cli.py status` -- print last run result

### Scheduling
- [x] Implement `src/scheduler.py` using `APScheduler`
  - Timezone-aware (configurable, default: `Asia/Kolkata`)
  - Graceful shutdown on Ctrl+C
  - Logs next scheduled run time on startup
- [x] Test: set time to 2 mins from now, verify it fires

**Done when:** Both `run` and `schedule` modes work end-to-end.

---

## Phase 6 -- BrowserUse Integration (Smart DOM-First)

**Goal:** Add real browser agent capability with intelligent strategy selection.

- [x] Add BrowserUse + LangChain dependencies to requirements
- [x] Run `playwright install chromium`
- [x] Implement `src/agent.py` -- Smart agent with tiered strategy
  - DOM-first: quick-extract -> DOM-only -> vision -> cloud fallback
  - Uses text model for DOM navigation, vision model only as fallback
  - Configurable strategy per-run via CLI `--strategy` flag
- [x] Implement `src/extractors.py` -- Playwright quick-extract
  - Video search (YouTube links from Google)
  - Google search results (titles + URLs)
  - Headline extraction (any news site)
  - Zero LLM, zero VRAM, instant results
- [x] Add `browser` section to `config.yaml` with strategy + cloud fallback
- [x] Add `--strategy` CLI flag to override strategy per-run
- [x] Test with simple tasks and video search tasks
- [x] Document strategy in README

**Done when:** `python cli.py run --task "browser:search for AI demo videos"` returns YouTube links without needing the vision model.

---

## Phase 7 -- Hardening & Enhancements (Pending)

- [ ] Add retry logic with exponential backoff for network calls
- [ ] Error alerts: if a task fails, send a short Telegram error message
- [ ] Add more news sources (configurable in `config.yaml`)
- [ ] Support multiple currency pairs
- [ ] Add `--since` flag to `status` command (show last N days)
- [ ] Windows startup / Task Scheduler integration for auto-start
- [ ] Add web dashboard (Flask/FastAPI) to browse results locally
- [ ] Expand quick-extract patterns (weather, stock prices, etc.)

---

## Model Reference

| Model | Parameters | Vision | Used For |
|---|---|---|---|
| `qwen3:4b` | 4B | No | News summarisation, formatting, DOM-based browser navigation |
| `qwen3-vl:4b` | 4B | Yes | Browser visual fallback (only when DOM fails) |
| `gemini-2.0-flash` | Cloud | Yes | Optional cloud fallback for complex visual tasks |

---

## Current Status

| Phase | Status |
|---|---|
| 1 -- Foundation | Done |
| 2 -- Fetchers | Done |
| 3 -- LLM Processing | Done |
| 4 -- Output Layer | Done |
| 5 -- CLI & Scheduling | Done |
| 6 -- BrowserUse (Smart) | Done |
| 7 -- Enhancements | Pending |
