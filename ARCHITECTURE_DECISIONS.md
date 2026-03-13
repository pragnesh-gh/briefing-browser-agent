# Architecture Decisions

This document records the key system design choices made in the Daily Briefing Agent project, the reasoning behind each, and the alternatives that were considered.

Current implementation note:

- This file is partly historical. Some early sections describe older strategy names and earlier rollout stages.
- The current code uses browser strategies `cloud`, `grok`, `local`, and `vision`.
- For the current file-by-file system view, read `intro_project.md`.
- For the simplest pipeline explanation, read `first_principles_pipeline.md`.

---

## Decision 1: DOM-First Strategy Over Vision-First

**Date:** 2026-02-28
**Status:** Implemented

### Context

The original browser agent (Phase 6) used `use_vision=True` by default, sending screenshots to the vision model (`qwen3-vl:4b`) on every step. This created a bottleneck:

- **Small vision models** (4B params) lack the visual understanding to reliably interpret complex pages like Google search results, video thumbnails, or dense layouts.
- **Large vision models** (7B+) are more capable but take 10-15s per inference on a VRAM-constrained GPU, causing multi-step tasks to exceed the timeout.
- Most browser automation tasks (clicking links, typing in forms, reading text) don't actually need vision -- the information is in the DOM.

### Decision

Switch to a **DOM-first tiered strategy** with four fallback levels:

1. **Quick-extract** (Playwright selectors) -- instant, no LLM
2. **DOM-only agent** (text model, `use_vision=False`) -- fast, low VRAM
3. **Vision agent** (vision model, `use_vision=True`) -- slower, for visual pages
4. **Cloud fallback** (optional, Gemini Flash) -- strongest, for complex visuals

### Alternatives Considered

| Alternative | Why rejected |
|---|---|
| Always use vision model | Too slow, too unreliable with small models |
| Use only cloud APIs | Adds cost and internet dependency; defeats "local-first" goal |
| Use a larger local vision model | Doesn't fit in available VRAM (8GB GPU) |
| Disable vision entirely | Would fail on genuinely visual pages (CAPTCHAs, image-heavy sites) |

### Consequences

- Most tasks complete at tier 1 or 2 (no vision model loaded)
- Vision model VRAM is only consumed when actually needed
- Cloud costs are near-zero (fallback only, cheap model)
- Slight complexity increase in agent.py (tiered logic)

---

## Decision 2: Playwright Quick-Extract Layer

**Date:** 2026-02-28
**Status:** Implemented

### Context

Many browser tasks follow predictable patterns: "search for X on Google", "find YouTube videos about Y", "get headlines from Z". For these, the LLM is unnecessary overhead -- a CSS selector can extract the answer instantly.

### Decision

Add `src/extractors.py` with pattern-matched Playwright extractors that bypass the LLM entirely. The system classifies the task using regex, then uses the appropriate extractor.

### Supported Patterns

| Pattern | What it extracts | How |
|---|---|---|
| `video_search` | YouTube video links from Google | Google video search + `a[href*='youtube.com/watch']` |
| `google_search` | Search result titles and URLs | Google search + `h3` elements with parent `<a>` |
| `headline_extract` | Headlines from any news site | Navigate + `h1/h2/h3` and `[class*='headline']` selectors |

### Alternatives Considered

| Alternative | Why rejected |
|---|---|
| Always use BrowserUse agent | Overkill for structured extraction; 10x slower |
| Use a dedicated search API (SerpAPI, etc.) | Adds a paid dependency and API key requirement |
| Hardcode URLs | Too brittle; doesn't generalise |

### Consequences

- Video search, Google search, and headline tasks complete in 2-3 seconds
- Zero VRAM usage for these tasks
- Pattern matching may miss edge cases (handled by falling through to tier 2)
- New patterns can be added by extending `_PATTERNS` dict and writing an extractor function
- Current implementation note: the feature still exists, but `config.yaml` currently sets `skip_quick_extract: true`, so quick-extract is disabled by default unless explicitly turned on.

---

## Decision 3: Text Model for DOM Navigation

**Date:** 2026-02-28
**Status:** Implemented

### Context

BrowserUse supports `use_vision=False`, which sends only the DOM text representation (accessibility tree) to the LLM instead of screenshots. When vision is off, a text-only model can drive the browser.

### Decision

Use `qwen3:4b` (text-only, 4B params) for DOM-based navigation. This is the same model already used for news summarisation and briefing formatting, so it's already loaded in VRAM.

### Why This Works

- BrowserUse extracts a rich DOM tree via Chrome DevTools Protocol
- The DOM includes element types, text content, interactivity, and bounding boxes
- A text model can parse this and decide which elements to click/type
- No screenshot processing means faster inference per step

### Alternatives Considered

| Alternative | Why rejected |
|---|---|
| Use the vision model for everything | Wastes VRAM on tasks that don't need vision |
| Use a separate navigation-specific model | Extra VRAM pressure; qwen3:4b is already loaded |
| Use a cloud text model for navigation | Adds latency and cost; local is fast enough |

### Consequences

- DOM-only navigation shares VRAM with the text pipeline (no extra model load)
- Faster per-step inference (~2-4s vs ~10-15s for vision)
- May fail on pages with poor semantic HTML (fallback to vision handles this)

---

## Decision 4: Timeout Increase (120s -> 180s)

**Date:** 2026-02-28
**Status:** Implemented

### Context

The original 120s timeout was tight for multi-step browser tasks. A typical task like "search for X, click a result, extract data" needs 6-10 agent steps. With vision inference at 10-15s per step, the timeout was regularly hit.

### Decision

Increase the default timeout to **180 seconds**. The cloud fallback gets 240s since cloud models have lower per-step latency but may need more steps.

### Alternatives Considered

| Alternative | Why rejected |
|---|---|
| Keep 120s | Too many timeouts on legitimate tasks |
| Set to 300s+ | Wastes time on genuinely stuck agents; better to fail fast and try next tier |
| Dynamic timeout based on task complexity | Over-engineering; hard to estimate complexity upfront |

### Consequences

- Multi-step tasks have breathing room
- Genuinely stuck agents still fail within a reasonable time
- Each tier has its own timeout opportunity (DOM-only 180s + vision 180s = 360s total max)

---

## Decision 5: Optional Cloud Vision Fallback (Gemini Flash)

**Date:** 2026-02-28
**Status:** Historical stage, later superseded by Decision 9

### Context

Some tasks genuinely need strong visual understanding that a 4B local model can't provide: complex layouts, image-based content, unusual UI patterns. A cloud vision model solves this without local VRAM pressure.

### Decision

Add **Gemini 2.0 Flash** as an optional tier-4 fallback. Disabled by default. Requires `GOOGLE_API_KEY` in `.env` and `browser.cloud_fallback.enabled: true` in config.

Current implementation note:

- This was an intermediate design stage.
- The current code no longer uses a separate `browser.cloud_fallback.enabled` switch.
- Cloud browser execution later became the default path and is described in Decision 9.

### Why Gemini Flash

| Factor | Gemini Flash | GPT-4o | Claude Sonnet |
|---|---|---|---|
| Vision quality | Strong | Strong | Strong |
| Cost per task | ~$0.001 | ~$0.01 | ~$0.01 |
| Speed | Fast | Medium | Medium |
| Free tier | Generous | Limited | Limited |

### Alternatives Considered

| Alternative | Why rejected |
|---|---|
| OpenAI GPT-4o | More expensive; similar quality for this use case |
| Anthropic Claude | More expensive; no significant advantage for browser tasks |
| No cloud fallback | Leaves genuinely visual tasks unsolvable |
| Cloud-first | Defeats the "local-first, no paid APIs" project philosophy |

### Consequences

- Zero cost when disabled (default)
- Trivial cost when used (< $0.01 per complex task)
- Requires one extra dependency (`langchain-google-genai`) only when enabled
- Preserves the "runs locally" default while offering an escape hatch

---

## Decision 6: Single Ollama Model Hot in VRAM

**Date:** 2026-02-28 (carried from original Phase 6)
**Status:** Maintained

### Context

The system runs on a consumer GPU (8GB VRAM). Loading multiple models simultaneously causes OOM errors or extreme slowdowns from VRAM thrashing.

### Decision

Configure Ollama to keep only **one model hot** in VRAM at a time:

```
OLLAMA_NUM_PARALLEL=1
OLLAMA_MAX_LOADED_MODELS=1
OLLAMA_FLASH_ATTENTION=1
OLLAMA_KV_CACHE_TYPE=q8_0
```

The DOM-first strategy reinforces this: the text model (`qwen3:4b`) handles most tasks, and the vision model only loads when actually needed (tier 3).

### Consequences

- Stable VRAM usage (~3-4GB for qwen3:4b)
- Model swap penalty (~5-10s) when switching from text to vision
- Acceptable because vision fallback is rare in practice

---

## Decision 7: Strategy Configurable at Three Levels

**Date:** 2026-02-28
**Status:** Implemented

### Context

Different tasks have different needs. A user might want to force vision mode for a specific task or always use DOM-only for speed.

### Decision

Strategy is configurable at three levels (highest priority wins):

1. **CLI flag:** `--strategy ...` (per-run override)
2. **config.yaml:** `browser.strategy: ...` (persistent default)
3. **Code default:** use the configured strategy if nothing is overridden

Current implementation note:

- Older names like `dom_only` and `dom_first` reflect an earlier design iteration.
- The current CLI and config use: `cloud`, `grok`, `local`, and `vision`.

### Consequences

- Default works well for most users once the configured strategy matches the hardware and API setup
- Power users can tune per-task via CLI
- No code changes needed to switch strategy

---

## Decision 8: VRAM-Optimised Ollama Startup Script

**Date:** 2026-02-28 (carried from original Phase 6)
**Status:** Maintained

### Context

Default Ollama settings waste VRAM on scratch buffers, fp16 KV caches, and parallel request slots that this project doesn't need.

### Decision

Provide `scripts/start_ollama.ps1` with environment variables that reduce VRAM usage by ~40-50%:

| Setting | Default | Ours | Savings |
|---|---|---|---|
| Flash attention | Off | On | ~30% KV cache reduction |
| KV cache type | fp16 | q8_0 | ~50% KV cache VRAM |
| Parallel requests | 4 | 1 | No duplicate model copies |
| Max loaded models | 3 | 1 | No idle models in VRAM |

### Consequences

- qwen3:4b fits comfortably in 8GB VRAM with room for OS/browser
- Slightly slower KV cache access (q8_0 vs fp16) -- not noticeable in practice
- Single request at a time (fine for single-user agent)

---

## Decision 9: Cloud-Primary Strategy (Gemini Flash)

**Date:** 2026-03-01
**Status:** Implemented (replaces DOM-first as default)

### Context

After testing the DOM-first strategy on an RTX 3050 Ti (4GB VRAM), we discovered:

- `qwen3:4b` takes **75 seconds per LLM call** — far too slow for interactive use
- The model frequently fails to produce valid JSON output for BrowserUse actions
- With only 4GB VRAM, model weights (~2.5GB) + KV cache (~1GB) + OS/display (~0.5GB) maxes out VRAM, causing CPU offloading
- Qwen3's built-in thinking mode (`<think>` tokens) adds massive overhead even when BrowserUse's `use_thinking` is disabled
- A 7B model physically cannot fit in 4GB VRAM

### Decision

Make **Gemini Flash** (cloud) the **primary** browser model, with local as a fallback for offline use.

Current implementation note:

- The current `config.yaml` uses `gemini-2.5-flash`.

New strategy order:
1. **Cloud (Gemini Flash)** — fast (~2-5s/step), strong vision, free tier (1000 req/day)
2. **Local DOM fallback** — offline mode when cloud is unavailable

### Why Gemini Flash

| Factor | Gemini Flash | Local qwen3:4b |
|---|---|---|
| Speed per step | ~2-5 seconds | ~60-75 seconds |
| Vision quality | Excellent | N/A (text only) |
| JSON reliability | Very high | Frequent failures |
| Cost | Free (1000 req/day) | Free (VRAM only) |
| VRAM usage | 0 | ~3.5GB |
| Requires internet | Yes | No |

### Free tier providers explored

| Provider | Free limits | Vision? |
|---|---|---|
| Google Gemini | 1000 req/day | Yes (strong) |
| OpenRouter | 50 req/day | Yes (various) |
| Groq | Rate-limited | Yes (Llama Vision) |
| Cerebras | Rate-limited | Limited |

Google Gemini was chosen for: largest free tier, strongest vision, best JSON output.

### Strategy modes (updated)

| Mode | When | What happens |
|---|---|---|
| `cloud` (new default) | Normal use | Gemini Flash -> local DOM fallback |
| `grok` | Alternate cloud provider | Grok -> local DOM fallback |
| `local` | Offline/no API | Quick-extract -> DOM-only -> local vision |
| `vision` | Legacy/testing | Local vision model only |

### Consequences

- Browser tasks now complete in 20-40 seconds (was 3+ minutes and failing)
- Free tier covers all normal use (daily briefing + testing)
- Local models still used for news summarisation (no API needed for that)
- `--strategy local` available for offline use
- Slight internet dependency for browser tasks (acceptable trade-off)

---

## Decision 10: xAI Grok as Alternative Cloud Provider

**Date:** 2026-03-01
**Status:** Implemented

### Context

Gemini 2.5 Flash free tier has tight limits: 5 RPM, 20 RPD. A single browser task using ~5-10 API calls means only 2-4 tasks per day. The 5 RPM limit also causes mid-task failures when the agent makes rapid successive calls. We needed a more generous alternative.

### Decision

Add **xAI Grok** as a second cloud provider, selectable via `strategy: grok` in config.yaml.

### Why Grok

| Factor | Gemini 2.5 Flash | xAI Grok |
|---|---|---|
| Free credits | 20 req/day, 5 RPM | $25 on signup (30 days) |
| Ongoing free | None (pay after free tier) | $150/mo with data sharing |
| Vision | Yes | Yes (grok-4-1-fast models) |
| API format | Google native | OpenAI-compatible |
| Cost per 1M tokens | N/A (free tier) | $0.20 input, $0.50 output |
| Context window | 1M tokens | 2M tokens |

### Implementation

Uses BrowserUse's built-in `ChatOpenAILike` adapter (OpenAI-compatible wrapper) pointed at `https://api.x.ai/v1`. No new dependencies required — the `openai` package is already a dependency of `browser-use`.

### Alternatives Considered

| Alternative | Why not chosen |
|---|---|
| OpenRouter | Only 50 req/day free, less predictable routing |
| Groq | Vision support limited, strict rate limits |
| Cerebras | Limited model selection, experimental |
| Increase Gemini to paid tier | Adds billing complexity, Grok gives more value |

### Consequences

- Users can switch between Gemini and Grok with a one-line config change
- Grok's $25 credit covers weeks of heavy browser automation use
- OpenAI-compatible API means any future provider can be added the same way
- Two independent cloud providers means better resilience

---

## Summary Timeline

| Date | Decision | Impact |
|---|---|---|
| 2026-02-28 | DOM-first strategy | Eliminated vision bottleneck for most tasks |
| 2026-02-28 | Playwright quick-extract | Instant results for known patterns (0 VRAM) |
| 2026-02-28 | Text model for DOM nav | Reuses existing model, halves inference time |
| 2026-02-28 | Timeout 120s -> 180s | Fewer false timeouts on legitimate tasks |
| 2026-02-28 | Gemini Flash cloud fallback | Escape hatch for complex visual tasks |
| 2026-02-28 | Single model hot in VRAM | Stable 4GB GPU operation |
| 2026-02-28 | 3-level strategy config | Flexible without code changes |
| 2026-02-28 | VRAM-optimised Ollama | ~40-50% VRAM savings |
| 2026-03-01 | Cloud-primary strategy | 75s/step -> 2-5s/step, reliable JSON, free |
| 2026-03-01 | xAI Grok alt provider | More generous quota, OpenAI-compatible |
