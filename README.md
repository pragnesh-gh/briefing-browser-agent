# Local-First Browsing Agent

A Python agent I built to explore browser automation under small-GPU limits. It uses a tiered execution path: fast Playwright extraction for structured tasks, local DOM-based control when that is enough, local vision as a fallback, and optional cloud models when local performance is not reliable enough.

---

## What it does

The main thing this project explores is browser task execution under hardware constraints:

1. Opens a real Chromium window and runs interactive browser tasks
2. Uses a tiered strategy instead of assuming one model or one tool path works for everything
3. Tries fast deterministic extraction first for simple structured pages
4. Falls back to local Ollama-based control or cloud models depending on the chosen strategy
5. Keeps the system usable on weaker local hardware instead of designing only for ideal setups

Example tasks:

```bash
python cli.py run --task "browser:what is the weather in Mumbai today"
python cli.py run --task "browser:find the top 3 AI news videos from this week and give me YouTube links"
python cli.py run --task "browser:go to reuters.com and return the top headline"
```

It opens a real Chromium window, navigates the web, and returns a result while you can watch the action log live.

The repo also includes a smaller daily briefing pipeline built around the same local-first mindset. On demand or on schedule, it:

1. Fetches the live EUR/INR exchange rate
2. Pulls the latest AI news from RSS feeds (TechCrunch, The Verge, VentureBeat)
3. Summarises the news using a local LLM running on your machine
4. Formats everything into a clean Telegram message
5. Sends it to your Telegram chat and saves a local copy

---

## Architecture

```
cli.py  ──────────────────────────────────────────────────────────
          |                                                        |
          |  run --task all                                        |  run --task browser:<goal>
          v                                                        v
   ┌─────────────────────┐                             ┌──────────────────────────┐
   │   Daily Pipeline    │                             │     Browser Agent        │
   │                     │                             │   (src/agent.py)         │
   │  currency fetcher   │                             │                          │
   │  (Free FX API)      │                             │  Strategy: cloud (default)
   │         +           │                             │  ┌──────────────────────┐│
   │  news fetcher       │                             │  │ 1. Cloud LLM + vision││
   │  (RSS feeds)        │                             │  │    Gemini / Grok      ││
   │         +           │                             │  │                      ││
   │  LLM summariser     │                             │  │ 2. Local DOM fallback ││
   │  (Ollama qwen3:4b)  │                             │  │    qwen3:4b offline   ││
   │         +           │                             │  └──────────────────────┘│
   │  Telegram sender    │                             │                          │
   └──────────┬──────────┘                             │  Chrome window opens,    │
              │                                        │  demo panel streams live │
              v                                        │  action log in browser   │
   results/YYYY-MM-DD.md                               └──────────────────────────┘
   results/YYYY-MM-DD.json
   results/history.json
```

---

## Source Layout

```
local-first-browsing-agent/
├── cli.py                   Entry point — all commands live here
├── config.yaml              All configuration — no need to touch source code
├── .env                     Secrets (API keys, tokens) — never committed
│
├── src/
│   ├── agent.py             BrowserUse agent with tiered strategy logic
│   ├── extractors.py        Playwright quick-extract (CSS selectors, no LLM)
│   ├── llm.py               Ollama model wrappers for text pipeline
│   ├── config.py            Config loader
│   ├── output.py            File saving and history tracking
│   ├── scheduler.py         APScheduler daily job
│   ├── telegram_sender.py   Telegram Bot API sender
│   └── fetchers/
│       ├── currency.py      FX rate fetcher (free API)
│       └── news.py          RSS feed parser
│
├── scripts/
│   └── start_ollama.ps1     VRAM-optimised Ollama startup
│
├── results/                 Auto-created — all run outputs go here
│   └── recordings/          Browser session videos (if enabled)
│
├── ARCHITECTURE_DECISIONS.md  Full record of design choices and reasoning
└── requirements.txt
```

---

## Capabilities

### 1. Daily Briefing Pipeline

- **Currency**: Live EUR/INR rate from a free FX API (no key needed)
- **News**: Parses RSS feeds from up to N sources, configurable in `config.yaml`
- **Summarisation**: `qwen3:4b` via Ollama — runs fully locally, no cloud needed
- **Delivery**: Telegram bot message + local JSON + Markdown files
- **Scheduling**: APScheduler cron job, default 07:00 IST, configurable

### 2. Browser Agent

Powered by [BrowserUse](https://github.com/browser-use/browser-use) v0.12.0 with a tiered execution strategy.

**Visual experience:** A real Chromium window opens for every task. A live demo panel appears on the right side of the browser showing each action the agent takes — similar to how Perplexity's Comet works.

**Strategy: `cloud` (default)**

```
Task → Gemini 2.5 Flash (vision enabled)
          ↓ if fails / unavailable
       qwen3:4b DOM-only (offline fallback)
          ↓ if fails
       "Task could not be completed"
```

**Strategy: `grok`**

```
Task → xAI Grok (vision enabled, OpenAI-compatible)
          ↓ if fails / unavailable
       qwen3:4b DOM-only (offline fallback)
```

**Strategy: `local`**

```text
Task -> Playwright quick-extract (optional, only if `skip_quick_extract: false`)
          -> otherwise / if pattern not matched
       qwen3:4b DOM-only agent
          -> if fails
       qwen3-vl:4b vision agent
```

**Strategy: `vision`**

```
Task → qwen3-vl:4b local vision model (legacy / testing only)
```

**What runs locally, what uses cloud:**

| Component | Where it runs |
|---|---|
| News summarisation | Local (Ollama qwen3:4b) |
| Briefing formatting | Local (Ollama qwen3:4b) |
| Browser agent (cloud strategy) | Cloud (Gemini / Grok) |
| Browser agent (local strategy) | Local (Ollama) |
| Currency fetch | Remote API (free, no key) |
| News fetch | Remote RSS (free, no key) |

### 3. Playwright Quick-Extract

For known structured tasks, the agent bypasses the LLM entirely and uses CSS selectors for instant results:

| Pattern detected | What it does | Speed |
|---|---|---|
| "find videos / YouTube links" | Google video search + extract `youtube.com/watch` hrefs | ~2s |
| "search for X" | Google search + extract result titles and URLs | ~2s |
| "headlines from [site]" | Navigate + scrape `h1/h2/h3` and `.headline` selectors | ~2s |

Current config note:

- In `config.yaml`, `skip_quick_extract: true`, so quick-extract is disabled by default.
- To enable it for `local` strategy, set `skip_quick_extract: false`.

### 4. Cookie Handling

`enable_default_extensions=True` in BrowserProfile auto-installs the "I still don't care about cookies" extension — cookie banners are dismissed automatically on all tasks.

---

## Setup

### 1. Create conda environment

```bash
conda create -n browserUse python=3.11
conda activate browserUse
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
python -m playwright install chromium
```

> On Windows, use `python -m playwright` — the `playwright` CLI is not added to PATH automatically.

### 3. Configure secrets

```bash
copy .env.example .env
```

Edit `.env`:

```env
TELEGRAM_BOT_TOKEN=your_bot_token_here
TELEGRAM_CHAT_ID=your_chat_id_here

# For cloud browser strategy — at least one of:
GOOGLE_API_KEY=your_google_api_key_here
# XAI_API_KEY=your_xai_api_key_here
```

**Get your Telegram chat ID:** Send any message to your bot, then open:
```
https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates
```
Find `"chat": {"id": 123456789}` — that number is your chat ID.

### 4. Get a cloud API key (for browser tasks)

**Option A — Google Gemini (default, recommended)**

1. Go to [aistudio.google.com/apikey](https://aistudio.google.com/apikey)
2. Click **Create API key** (no credit card, no billing needed)
3. Add to `.env` as `GOOGLE_API_KEY`

Free tier: **5 requests/minute, 20 requests/day** for Gemini 2.5 Flash.

**Option B — xAI Grok**

1. Create an account at [console.x.ai](https://console.x.ai)
2. Generate an API key — $25 free credits are applied automatically
3. Add to `.env` as `XAI_API_KEY`
4. Set `strategy: grok` in `config.yaml`

> Optionally enable **Settings → Data Sharing** in the xAI console for $150/month in ongoing credits.

### 5. Start Ollama

```bash
ollama pull qwen3:4b          # text model (required)
ollama pull qwen3-vl:4b       # vision model (only for local/vision strategy)
```

For VRAM-optimised startup on 4-8GB GPU:

```powershell
.\scripts\start_ollama.ps1
```

This sets flash attention, q8_0 KV cache, and single model hot in VRAM — reduces VRAM usage by ~40%.

### 6. Verify

```bash
python cli.py status
# → "No runs recorded yet." means everything is wired up correctly
```

---

## CLI Reference

### `run` — execute immediately

```bash
python cli.py run [--task TASK] [--dry-run] [--strategy STRATEGY]
```

| Flag | Description |
|---|---|
| `--task all` | Full pipeline: currency + news + summarise + Telegram (default) |
| `--task currency` | Print EUR/INR rate only |
| `--task news` | Print news headlines only (no LLM) |
| `--task "browser:<goal>"` | Open Chromium and complete the goal |
| `--dry-run` | Print briefing to console, skip Telegram and file saving |
| `--strategy <name>` | Override browser strategy: `cloud` \| `grok` \| `local` \| `vision` |

#### Examples

```bash
# Full morning briefing, preview without sending
python cli.py run --dry-run

# Check the exchange rate
python cli.py run --task currency

# Fetch and print headlines (no LLM)
python cli.py run --task news

# Browser tasks (cloud strategy by default)
python cli.py run --task "browser:check weather in Mumbai today"
python cli.py run --task "browser:find the top AI demo videos from this week"
python cli.py run --task "browser:go to reuters.com and return the top 3 headlines"

# Force a different strategy for one run
python cli.py run --task "browser:find AI news" --strategy grok
python cli.py run --task "browser:find AI news" --strategy local
```

---

### `schedule` — run daily at a set time

```bash
python cli.py schedule [--time HH:MM]
```

Starts a blocking scheduler. Runs the full pipeline once per day at the configured time. Press `Ctrl+C` to stop.

```bash
# Default: 07:00 IST from config.yaml
python cli.py schedule

# Override to a specific time
python cli.py schedule --time 08:30

# Test: trigger 2 minutes from now
python cli.py schedule --time 14:05
```

---

### `status` — show last run

```bash
python cli.py status
```

```
Last run  : 2026-03-04
Status    : success
EUR/INR   : 90.12
Articles  : 9
```

---

## Configuration (`config.yaml`)

All behaviour is controlled here. No source code changes needed.

```yaml
# ── Text pipeline ────────────────────────────────────────────────
ollama:
  text_model: qwen3:4b          # news summarisation + briefing formatting
  vision_model: qwen3-vl:4b     # local vision fallback only
  num_ctx: 4096
  base_url: http://localhost:11434

# ── Delivery ─────────────────────────────────────────────────────
telegram:
  token_env: TELEGRAM_BOT_TOKEN
  chat_id_env: TELEGRAM_CHAT_ID

schedule:
  time: "07:00"
  timezone: Asia/Kolkata

currency:
  base: EUR
  target: INR

# ── News sources ─────────────────────────────────────────────────
news:
  max_per_source: 3
  sources:
    - name: TechCrunch AI
      url: https://techcrunch.com/category/artificial-intelligence/feed/

# ── Browser agent ────────────────────────────────────────────────
browser:
  strategy: cloud       # cloud | grok | local | vision

  headless: false       # false = Chrome window opens so you can watch
  demo_mode: true       # live action log panel in the browser
  record_video: false   # true = saves .mp4 to results/recordings/
  task_timeout: 180     # seconds before a local task is force-stopped

  # Cloud: Google Gemini
  cloud:
    model: gemini-2.5-flash
    timeout: 240

  # Cloud: xAI Grok
  grok:
    model: grok-4-1-fast-reasoning
    use_vision: true
    timeout: 240

  # Local agent tuning (only affects local/vision strategies)
  max_actions_per_step: 3
  max_failures: 3
  use_thinking: false
  use_judge: false
  enable_planning: false
  low_vram: true
  num_batch: 128
  screenshot_width: 800
  screenshot_height: 600
```

### Adding more news sources

Any RSS feed works:

```yaml
news:
  sources:
    - name: MIT Technology Review
      url: https://www.technologyreview.com/topic/artificial-intelligence/feed/
    - name: Wired AI
      url: https://www.wired.com/feed/tag/ai/latest/rss
    - name: Ars Technica
      url: https://feeds.arstechnica.com/arstechnica/index
```

---

## Output Files

Every successful full run saves:

| File | Contents |
|---|---|
| `results/YYYY-MM-DD.json` | Raw structured data: currency rate, news items, briefing text |
| `results/YYYY-MM-DD.md` | The formatted briefing in Markdown |
| `results/history.json` | Rolling log of all runs (used by `status` command) |
| `results/recordings/` | Browser session `.mp4` videos (only if `record_video: true`) |

---

## Models

| Model | Runs on | Used for |
|---|---|---|
| `gemini-2.5-flash` | Google cloud | Browser agent — cloud strategy (default) |
| `grok-4-1-fast-reasoning` | xAI cloud | Browser agent — grok strategy |
| `qwen3:4b` | Local (Ollama) | News summarisation, briefing formatting, local DOM fallback |
| `qwen3-vl:4b` | Local (Ollama) | Local vision fallback (local/vision strategy only) |

**VRAM requirements (local models):**

| Model | VRAM |
|---|---|
| `qwen3:4b` | ~2.5 GB |
| `qwen3-vl:4b` | ~3.3 GB |
| Both simultaneously | Not supported — single model hot in VRAM |

---

## Key Design Decisions

A full record of every architectural choice, alternatives considered, and consequences is in [`ARCHITECTURE_DECISIONS.md`](ARCHITECTURE_DECISIONS.md). Summary:

| Decision | Why |
|---|---|
| **Cloud-primary browser strategy** | Local qwen3:4b takes 75s/step on 4GB VRAM due to CPU offloading. Cloud (Gemini Flash) does the same in 2-5s with better vision and reliable JSON. |
| **DOM-first for local strategy** | Most browser tasks don't need screenshots — the DOM accessibility tree is enough. Text model is already in VRAM for the news pipeline. |
| **Playwright quick-extract layer** | Video search, Google search, and headline tasks have predictable structure. CSS selectors extract results in ~2s with zero LLM calls. |
| **`enable_default_extensions=True`** | Automatically dismisses cookie banners on all sites. Without this, the agent would stall waiting for manual cookie acceptance. |
| **Gemini Flash over GPT-4o / Claude** | Comparable vision quality, 10x cheaper, generous free tier. |
| **xAI Grok as second provider** | Gemini's 5 RPM / 20 RPD limits cause mid-task failures. Grok's $25 credit + OpenAI-compatible API gives much more headroom. |
| **Single model hot in VRAM** | 4GB VRAM cannot hold two models. Ollama is configured to evict the current model before loading the next. |
| **VRAM-optimised Ollama flags** | Flash attention + q8_0 KV cache + single parallel slot reduces VRAM usage ~40% vs defaults, making qwen3:4b viable on 4GB. |

---

## Troubleshooting

**Browser task crashes mid-way with 429 error**
- You've hit the Gemini 5 RPM rate limit. Either wait a minute and retry, or switch to `--strategy grok` for a run.

**`qwen3:4b` times out (local strategy)**
- Expected on 4GB VRAM — the model CPU-offloads, taking 60-75s per step. Switch to `--strategy cloud`.

**Cookie banner blocks the agent**
- Should be handled automatically. If not, check that `enable_default_extensions` is `True` in `_make_profile()` in `src/agent.py`.

**Telegram message not arriving**
- Run `python cli.py status` to confirm a run completed.
- Verify `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` in `.env`.
- Make sure you've started a conversation with your bot first (send it `/start`).

**Ollama model not found**
- Run `ollama list` to check what's installed.
- Pull the missing model: `ollama pull qwen3:4b`




