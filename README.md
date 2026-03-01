# Daily Briefing Agent

A locally-run Python agent that delivers a personalised morning briefing to your Telegram every day at 7 AM. No paid APIs. No cloud. Everything runs on your own machine.

**What it sends you:**
- EUR -> INR exchange rate
- Top AI news headlines (TechCrunch, VentureBeat) summarised by a local LLM
- Formatted as a clean Telegram Markdown message

**Phase 6+:** A BrowserUse agent that can open a real Chromium window and navigate the web for any task you define — now with a smart DOM-first strategy that eliminates the vision model bottleneck.

---

## Architecture

```
CLI (cli.py)
    |
    |-- run          (one-shot)
    '-- schedule     (APScheduler -> 7 AM daily)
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
              v
     LLM Processing (Ollama)
     - Summarise news       <- qwen3:4b
     - Format briefing      <- qwen3:4b
              |
    +---------+-----------+
    |                     |
    v                     v
Telegram Sender      Local Output
(Bot API)            results/YYYY-MM-DD.json
                     results/YYYY-MM-DD.md
                     results/history.json

------------------------------------------
Phase 6: Smart Browser Agent (DOM-first)
  1. Quick-extract (Playwright selectors, no LLM)
  2. DOM-only agent (text model, fast)
  3. Vision fallback (local vision model)
  4. Cloud fallback (optional, Gemini Flash)
------------------------------------------
```

---

## Setup

### 1. Create and activate conda environment

```bash
conda create -n browserUse python=3.11
conda activate browserUse
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Install Playwright browser

On Windows, use `python -m playwright` -- the `playwright` CLI is not auto-added to PATH.

```bash
python -m playwright install chromium
```

### 4. Configure secrets

```bash
copy .env.example .env
```

Edit `.env` and fill in:

```
TELEGRAM_BOT_TOKEN=your_bot_token_here
TELEGRAM_CHAT_ID=your_chat_id_here
```

To find your chat ID -- send any message to your bot, then visit:
```
https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates
```
Look for `"chat": {"id": 123456789}` -- that number is your chat ID.

### 5. Make sure Ollama is running

```bash
ollama list   # should show qwen3:4b and qwen3-vl:4b
```

For VRAM-optimised startup, use the included script:
```powershell
.\scripts\start_ollama.ps1
```

### 6. Verify setup

```bash
python cli.py status
# -> "No runs recorded yet." means everything wired up correctly
```

---

## CLI Reference

### `run` -- execute immediately (one-shot)

```bash
python cli.py run
```

Runs the full pipeline: fetch currency -> fetch news -> summarise -> format -> send Telegram -> save files.

#### Flags

| Flag | What it does |
|---|---|
| `--dry-run` | Prints the formatted briefing to console. Skips Telegram send and file saving. |
| `--task <name>` | Run only one part of the pipeline (see task options below). |
| `--strategy <name>` | Override browser strategy: `cloud`, `local`, `vision`. |

#### `--task` options

| Value | What runs |
|---|---|
| `all` | Full pipeline (default) |
| `currency` | Fetch and print the EUR/INR rate only |
| `news` | Fetch and print news headlines only |
| `browser:<goal>` | Open Chromium and complete any goal you describe |

#### Examples

```bash
# Full run, preview only
python cli.py run --dry-run

# Check the exchange rate
python cli.py run --task currency

# See today's news headlines (no LLM)
python cli.py run --task news

# Browser agent (uses Gemini Flash by default)
python cli.py run --task "browser:search for latest AI news videos and give me YouTube links"
python cli.py run --task "browser:go to reuters.com and return the top headline"
python cli.py run --task "browser:check what the weather is like in Mumbai today"

# Force a specific strategy for this run
python cli.py run --task "browser:find AI demo videos" --strategy local
python cli.py run --task "browser:find AI demo videos" --strategy vision
```

---

### `schedule` -- run daily at a set time

```bash
python cli.py schedule
```

Starts a blocking scheduler. Runs the full pipeline once per day at the configured time. Press `Ctrl+C` to stop.

#### Flags

| Flag | What it does |
|---|---|
| `--time HH:MM` | Override the schedule time (24-hour format). Useful for testing. |

#### Examples

```bash
# Use the time set in config.yaml (default: 07:00 IST)
python cli.py schedule

# Override to run at 8:30 AM
python cli.py schedule --time 08:30

# Test: set to 2 minutes from now, watch it fire
python cli.py schedule --time 14:05
```

---

### `status` -- show last run

```bash
python cli.py status
```

Reads `results/history.json` and prints a summary of the most recent run.

```
Last run  : 2026-02-28
Status    : success
EUR/INR   : 107.3321
Articles  : 6
```

---

## Browser Agent -- Cloud-Primary Strategy

The browser agent uses **Gemini Flash** (cloud) as the primary model for browser tasks. It's fast (~2-5s per step), has strong vision, and the free tier covers all normal use.

### How it works

```
Task arrives
    |
    v
[1] Gemini Flash (cloud, vision enabled)
    |-- Success? -> Return result
    |-- Fail/unavailable? -> continue
    v
[2] Local DOM-only agent (qwen3:4b, offline fallback)
    |-- Success? -> Return result
    '-- Fail? -> "All strategies exhausted"
```

### Strategy modes

| Mode | When to use | What happens |
|---|---|---|
| `cloud` (default) | Normal use | Gemini Flash -> local DOM fallback |
| `local` | Offline / no API key | Quick-extract -> DOM-only -> local vision |
| `vision` | Legacy / testing | Local vision model only |

### Watching it work

When you run any `browser:` task:

1. **A real Chromium window opens** (`headless: false`) -- you see every page, click, and scroll.
2. **A demo panel appears on the right side** (`demo_mode: true`) -- a live log streams inside the browser.
3. **Optional video recording** (`record_video: true`) -- saves an `.mp4` to `results/recordings/`.
4. **Console shows the strategy** -- you see which model is driving.

---

## Configuration (`config.yaml`)

All behaviour is controlled here -- no need to touch source code.

```yaml
ollama:
  text_model: qwen3:4b          # LLM for news summarisation and briefing formatting
  num_ctx: 4096
  base_url: http://localhost:11434

browser:
  strategy: cloud          # cloud | local | vision
  headless: false
  demo_mode: true
  task_timeout: 180

  cloud:
    model: gemini-2.0-flash    # fast, free tier (1000 req/day)
    timeout: 240
```

See `config.yaml` for the full reference with all options documented.

---

## Cloud Setup (Gemini Flash)

1. Get a free API key from [Google AI Studio](https://aistudio.google.com/) (no credit card)
2. Add to `.env`:
   ```
   GOOGLE_API_KEY=your_key_here
   ```
3. Install the dependency:
   ```bash
   pip install langchain-google-genai
   ```

Free tier: 1,000 requests/day. Each browser task uses ~5-10 requests. That's **100+ tasks/day for free**.

### Other free vision API providers

| Provider | Free tier | Vision? | Notes |
|---|---|---|---|
| Google Gemini | 1000 req/day | Strong | Best free tier, used by default |
| OpenRouter | 50 req/day | Various | Good for trying different models |
| Groq | Rate-limited | Llama Vision | Ultra-fast inference |
| Cerebras | Rate-limited | Limited | Experimental |

---

## Output Files

Every successful `run` saves three files:

| File | Contents |
|---|---|
| `results/YYYY-MM-DD.json` | Raw structured data (currency + news + briefing text) |
| `results/YYYY-MM-DD.md` | The formatted briefing in Markdown |
| `results/history.json` | Rolling log of all runs (used by `status` command) |
| `results/recordings/` | Browser session videos (if `record_video: true`) |

---

## Adding More News Sources

Edit `config.yaml` -- add any RSS feed:

```yaml
news:
  sources:
    - name: MIT Tech Review AI
      url: https://www.technologyreview.com/topic/artificial-intelligence/feed/
    - name: Wired AI
      url: https://www.wired.com/feed/tag/ai/latest/rss
```

---

## Models Used

| Model | Type | Used for |
|---|---|---|
| `gemini-2.0-flash` | Cloud Vision | Browser agent (primary) -- fast, strong, free tier |
| `qwen3:4b` | Local Text | News summarisation, briefing formatting, local DOM fallback |
| `qwen3-vl:4b` | Local Vision | Legacy/offline fallback only |

`gemini-2.0-flash` requires a free Google API key. `qwen3:4b` runs locally via Ollama (no API key needed).

---

## Design Decisions

See [ARCHITECTURE_DECISIONS.md](ARCHITECTURE_DECISIONS.md) for a detailed record of all system design choices and the reasoning behind them.
