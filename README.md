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
| `--strategy <name>` | Override browser strategy: `dom_first`, `vision`, `dom_only`. |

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

# Browser agent (uses smart DOM-first strategy by default)
python cli.py run --task "browser:search for latest AI news videos and give me YouTube links"
python cli.py run --task "browser:go to reuters.com and return the top headline"
python cli.py run --task "browser:check what the weather is like in Mumbai today"

# Force a specific strategy for this run
python cli.py run --task "browser:find AI demo videos" --strategy dom_only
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

## Browser Agent -- Smart Navigation Strategy

The browser agent uses a tiered strategy called **DOM-first** to maximise reliability and speed while minimising VRAM usage.

### How it works

```
Task arrives
    |
    v
[1] Quick-extract (Playwright selectors)
    |-- Match? -> Return instantly (no LLM, no VRAM)
    |-- No match? -> continue
    v
[2] DOM-only agent (text model: qwen3:4b)
    |-- Success? -> Return result
    |-- Fail/timeout? -> continue
    v
[3] Vision agent (vision model: qwen3-vl:4b)
    |-- Success? -> Return result
    |-- Fail/timeout? -> continue
    v
[4] Cloud fallback (optional: Gemini Flash)
    |-- Success? -> Return result
    '-- Fail? -> "All strategies exhausted"
```

### Strategy modes

| Mode | When to use | What happens |
|---|---|---|
| `dom_first` (default) | Most tasks | Tries all 4 tiers in order. Best reliability. |
| `dom_only` | Simple extraction tasks | Only tiers 1-2. Fastest, lowest VRAM. |
| `vision` | Visual/image-heavy pages | Only tier 3. Uses vision model directly. |

### Quick-extract patterns

The quick-extract layer recognises these task patterns and uses Playwright selectors (no LLM):

| Pattern | Example task |
|---|---|
| Video search | "search for BrowserUse demo videos" |
| Google search | "search for latest AI news and return top 3 results" |
| Headline extraction | "go to reuters.com and return the top headline" |

### Watching it work

When you run any `browser:` task:

1. **A real Chromium window opens** (`headless: false`) -- you see every page, click, and scroll.
2. **A demo panel appears on the right side** (`demo_mode: true`) -- a live log streams inside the browser.
3. **Optional video recording** (`record_video: true`) -- saves an `.mp4` to `results/recordings/`.
4. **Console shows the strategy** -- you see which tier succeeded.

---

## Configuration (`config.yaml`)

All behaviour is controlled here -- no need to touch source code.

```yaml
ollama:
  text_model: qwen3:4b          # LLM for news, formatting, and DOM-based navigation
  vision_model: qwen3-vl:4b     # LLM for visual fallback (only used when DOM fails)
  num_ctx: 4096
  base_url: http://localhost:11434

browser:
  strategy: dom_first    # dom_first | vision | dom_only
  headless: false
  demo_mode: true
  record_video: false
  task_timeout: 180      # seconds (bumped from 120 for multi-step tasks)

  cloud_fallback:
    enabled: false       # set true + add GOOGLE_API_KEY to .env
    model: gemini-2.0-flash
    timeout: 240
```

See `config.yaml` for the full reference with all options documented.

---

## Cloud Vision Fallback (Optional)

For tasks that need strong visual understanding (complex layouts, CAPTCHAs, image-heavy pages), you can enable a cloud vision fallback:

1. Get a Google API key from [Google AI Studio](https://aistudio.google.com/)
2. Add to `.env`:
   ```
   GOOGLE_API_KEY=your_key_here
   ```
3. Install the dependency:
   ```bash
   pip install langchain-google-genai
   ```
4. Enable in `config.yaml`:
   ```yaml
   browser:
     cloud_fallback:
       enabled: true
   ```

The cloud fallback only triggers when all local strategies fail. It costs fractions of a cent per task.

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
| `qwen3:4b` | Text | News summarisation, briefing formatting, DOM-based browser navigation |
| `qwen3-vl:4b` | Vision + Text | Browser agent visual fallback (only when DOM mode fails) |
| `gemini-2.0-flash` | Cloud Vision | Optional cloud fallback for complex visual tasks |

The first two run locally via Ollama. No API keys required for normal operation.

---

## Design Decisions

See [ARCHITECTURE_DECISIONS.md](ARCHITECTURE_DECISIONS.md) for a detailed record of all system design choices and the reasoning behind them.
