# First Principles Pipeline

This document explains the project in the simplest useful way.

The goal is to help a coding agent or developer understand not just what happens, but why the project is built this way.

## One-Screen Flow Diagram

```text
                              +------------------+
                              | User or Scheduler |
                              +---------+--------+
                                        |
                                        v
                                  +-----+-----+
                                  |   cli.py   |
                                  +-----+-----+
                                        |
                    +-------------------+-------------------+
                    |                                       |
                    v                                       v
          +---------+---------+                   +---------+---------+
          | Daily Briefing    |                   | Browser Task      |
          | Pipeline          |                   | Pipeline          |
          +---------+---------+                   +---------+---------+
                    |                                       |
                    v                                       v
         +----------+----------+                  +---------+-------------------+
         | fetch_currency()    |                  | pick browser strategy      |
         | src/fetchers/       |                  | from config or CLI         |
         | currency.py         |                  +---------+-------------------+
         +----------+----------+                            |
                    |                                       v
                    v                            +----------+------------------------------+
         +----------+----------+                 | cloud: Gemini -> local DOM fallback     |
         | fetch_news()        |                 | grok: Grok -> local DOM fallback        |
         | src/fetchers/       |                 | local: quick-extract? -> DOM -> vision  |
         | news.py             |                 | vision: local vision only               |
         +----------+----------+                 +----------+------------------------------+
                    |                                       |
                    v                                       v
         +----------+----------+                  +---------+---------+
         | summarize_news()    |                  | return final      |
         | src/llm.py          |                  | browser result    |
         +----------+----------+                  +-------------------+
                    |
                    v
         +----------+----------+
         | format_briefing()   |
         | src/llm.py          |
         +----------+----------+
                    |
          +---------+---------+
          |                   |
          v                   v
+---------+---------+ +-------+---------+
| save_results()    | | send_briefing() |
| src/output.py     | | telegram_sender |
+---------+---------+ +-------+---------+
          |                   |
          v                   v
   results/*.json/.md      Telegram chat
```

## Start From The Main Idea

The project has one simple promise:

- every day, collect useful information, turn it into a short briefing, and send it to Telegram
- when asked, open a browser and complete a web task

That means the system needs two different kinds of pipelines:

1. a data pipeline for the daily briefing
2. an action pipeline for browser automation

These are different jobs, so the code keeps them separate.

## Why `cli.py` Is The Front Door

Everything starts in `cli.py`.

Why?

- a command line app is simple to run and debug
- one file can route all commands
- it works for manual runs and for scheduled runs
- it is easy to test each part one by one

From first principles, a small project should have one obvious entry point. This project does that.

## Why Config And Secrets Are Separate

Two files control runtime behavior:

- `config.yaml`: normal settings
- `.env`: secret values

This split is important.

Why keep them separate?

- settings like schedule time or news feeds are safe to edit often
- secrets like Telegram tokens and API keys should not be committed
- this keeps code cleaner because behavior changes do not always need code edits

In plain words:

- `config.yaml` tells the project how to behave
- `.env` proves the project is allowed to talk to outside services

## Daily Briefing Pipeline From First Principles

The daily pipeline is built as a chain. Each step does one job and passes clean data to the next step.

### Step 1: Fetch Currency

File:

- `src/fetchers/currency.py`

What it does:

- asks a remote currency API for the latest exchange rate
- if the first API fails, it tries a second API

Why this step exists:

- exchange rates change often
- hardcoding the value would make the briefing stale

Why two sources were chosen:

- live data can fail for network or service reasons
- a fallback gives the system a second chance without changing the rest of the pipeline

Simple idea:

- get one number from the internet
- turn it into a small dictionary the rest of the project can trust

### Step 2: Fetch News

File:

- `src/fetchers/news.py`

What it does:

- reads RSS feeds
- collects article metadata
- removes likely duplicates

Why RSS was chosen:

- RSS is simple and free
- it avoids scraping full websites for the daily briefing
- it usually gives title, link, date, and summary already structured

Why deduplication exists:

- multiple sources may cover the same story
- a morning briefing should not repeat itself

How deduplication works:

- it compares title words
- if the overlap is high enough, the new item is treated as a duplicate

This is not perfect, but it is cheap and good enough for a small briefing tool.

### Step 3: Summarize The News

File:

- `src/llm.py`

What it does:

- sends the collected news items to a local Ollama text model
- asks for a short summary

Why use a local model here:

- the daily briefing happens often, so cost matters
- the news text is not huge, so a small local model is enough
- this keeps the core daily briefing working even without cloud browser APIs

Why summarization is a separate step:

- raw RSS summaries are noisy
- later steps should work with cleaner, shorter text

In simple terms:

- many headlines go in
- a smaller set of useful points comes out

### Step 4: Format The Briefing

File:

- `src/llm.py`

What it does:

- takes currency data and news summary
- asks the model to produce a Telegram-friendly message

Why formatting is separate from summarization:

- summarizing answers: "what matters?"
- formatting answers: "how should it be shown to a human?"

This split is useful because you can change the style of the message without changing the news summarization logic.

### Step 5: Save Results

File:

- `src/output.py`

What it does:

- writes one JSON file
- writes one Markdown file
- updates `results/history.json`

Why save both JSON and Markdown:

- JSON is for machines and debugging
- Markdown is for humans

Why save before sending to Telegram:

- local output gives a record even if Telegram delivery fails later
- it helps debugging because the run result is preserved on disk

One detail that matters:

- dates are saved using UTC in the current code
- the scheduler uses `Asia/Kolkata` by default

So the run time and the output date can disagree near midnight. That is a real technical detail, not just a cosmetic one.

### Step 6: Send To Telegram

File:

- `src/telegram_sender.py`

What it does:

- reads the bot token and chat id from `.env`
- sends the briefing
- splits the message if it is longer than Telegram's limit

Why this step is last:

- sending is the final delivery step
- if earlier steps fail, there is nothing useful to send

Why message splitting exists:

- Telegram has a maximum message size
- without splitting, long briefings would fail

## Scheduling From First Principles

Files:

- `cli.py`
- `src/scheduler.py`

What scheduling does:

- runs the same daily pipeline at a fixed time every day

Why APScheduler was used:

- the project only needs one predictable daily job
- APScheduler is enough for cron-like timing without adding a full server

Why the scheduler is blocking:

- this is a small single-purpose tool
- a blocking process is simpler than a background service manager inside the app

Simple model:

- wait until the right time
- call the same pipeline function that manual runs call

That means manual runs and scheduled runs stay consistent.

## Browser Pipeline From First Principles

Browser tasks are a different kind of problem.

The daily briefing mostly reads and summarizes data.
Browser tasks must act inside a live browser.

So the browser path needs its own logic.

### Browser Strategy Diagram

```text
browser task
   |
   v
read browser.strategy
   |
   +--> cloud  -> Gemini vision agent -> local DOM fallback
   |
   +--> grok   -> Grok vision agent   -> local DOM fallback
   |
   +--> local  -> quick-extract? -> local DOM -> local vision
   |
   +--> vision -> local vision only
```

## Why There Are Multiple Browser Strategies

There is no single best browser method for every machine and every task.

The project supports several strategies because of tradeoffs:

- cloud models are fast and strong, but need internet and API keys
- local models are private and offline, but can be slow on small GPUs
- selector-based extraction is fastest, but only works for known patterns

From first principles, the system needs a fallback ladder because browser tasks are less predictable than RSS and exchange-rate fetches.

## Cloud Strategy

Main file:

- `src/agent.py`

What it does:

- uses Gemini as the main browser model
- if that fails, falls back to local DOM-based Ollama

Why cloud is the default now:

- local browser control with a small model was too slow
- cloud models are better at vision and action planning
- cloud models give more reliable structured outputs for Browser Use

This decision is documented in `ARCHITECTURE_DECISIONS.md`.

Simple summary:

- for browser work, speed and reliability mattered more than being fully local

## Grok Strategy

Main file:

- `src/agent.py`

What it does:

- uses xAI Grok through an OpenAI-compatible API shape
- if that fails, falls back to local DOM-based Ollama

Why it exists:

- one provider can hit limits or fail
- a second provider gives flexibility and more quota options

From first principles:

- browser work is fragile enough already
- relying on only one cloud provider would create an avoidable single point of failure

## Local Strategy

Main files:

- `src/agent.py`
- `src/extractors.py`

What it does:

- can use quick-extract for known task patterns
- otherwise uses local DOM mode first
- if needed, falls back to local vision mode

Why local mode still exists:

- offline use still matters
- local-only runs avoid cloud dependence
- some users prefer local processing for privacy or cost reasons

### Quick-Extract

File:

- `src/extractors.py`

What it does:

- uses direct Playwright selectors for known tasks
- does not use an LLM at all

Why this was added:

- some tasks are almost mechanical
- using a full agent for those tasks wastes time and compute

Example:

- finding YouTube links from a Google video search does not need "reasoning"
- it mainly needs the right selectors

Important current detail:

- the code supports quick-extract
- the current config sets `skip_quick_extract: true`
- so quick-extract is disabled by default right now

That means the feature exists, but the default path chooses the full Browser Use flow instead.

### DOM Mode

File:

- `src/agent.py`

What it means in simple words:

- the model reads the page structure as text instead of looking at screenshots

Why this matters:

- screenshots are expensive for small local models
- many tasks can be solved just by reading buttons, links, and text from the page structure

Think of the DOM as a text map of the page.
The model does not "see" the page like a person.
It reads a structured description of the page.

Why this decision was taken:

- it saves VRAM
- it is faster than vision on weaker hardware
- most pages can be navigated this way

### Vision Mode

File:

- `src/agent.py`

What it does:

- uses a vision model for pages where the DOM is not enough

Why it exists:

- some pages are too visual
- some layouts are hard to understand from structure alone

Why it is not the default for everything:

- local vision models are heavier and slower
- always using vision would waste resources on easy tasks

## Why The Project Uses One Model For Daily Text And Another Path For Browser Work

This is one of the most important design choices.

Daily briefing work is mostly text transformation:

- summarize
- format

A local text model is enough for that.

Browser work is different:

- it needs decisions step by step
- sometimes it needs vision
- it needs reliable structured outputs for actions

So the project split the problem:

- local Ollama for daily briefing
- cloud-first Browser Use for browser tasks

This is a practical engineering decision, not a philosophical one.
It matches the actual strengths of each tool.

## Why Results Are Saved To Disk

Saving results may look optional, but it is important.

Reasons:

- you can inspect old runs
- `status` can show the last run
- failures are easier to debug if the last good result is preserved
- other tools can read the JSON later

This is why the project writes both daily output files and a rolling history file.

## Why The Project Is Split Into Small Files

From first principles, each file should answer one question.

Examples:

- `currency.py`: how do we get exchange rates?
- `news.py`: how do we get news items?
- `llm.py`: how do we turn raw text into a readable briefing?
- `output.py`: how do we store results?
- `telegram_sender.py`: how do we deliver the result?
- `agent.py`: how do browser tasks run?
- `extractors.py`: which browser tasks can skip the LLM?

This separation makes edits safer.
A change in one part is less likely to break another part.

## Key Decisions And Why They Were Taken

This section summarizes the most important choices in plain language.

### 1. Use a CLI as the main interface

Reason:

- simple to run
- simple to schedule
- simple to debug

### 2. Use `config.yaml` and `.env`

Reason:

- behavior and secrets should not be mixed
- many changes should not require source edits

### 3. Use RSS for news

Reason:

- free
- structured
- easier than scraping pages directly

### 4. Use a local Ollama text model for daily briefing

Reason:

- low ongoing cost
- enough quality for summarization and formatting
- keeps the core daily job mostly local

### 5. Save JSON and Markdown

Reason:

- JSON is good for machines
- Markdown is good for humans

### 6. Use cloud-first browser strategy

Reason:

- local browser agents were too slow on weaker GPUs
- cloud models gave better speed, vision, and structured outputs

### 7. Keep local browser fallback

Reason:

- offline mode still matters
- cloud services can fail or be unavailable

### 8. Add quick-extract shortcuts

Reason:

- some browser tasks do not need a full agent
- selectors are faster and simpler when the task pattern is known

### 9. Use DOM mode before vision in local runs

Reason:

- cheaper than vision
- faster on weak hardware
- many tasks only need page structure, not image understanding

### 10. Keep only one Ollama model hot in VRAM

Reason:

- smaller GPUs cannot comfortably hold multiple models
- this reduces memory pressure and instability

## Common Confusions, Demystified

### "What is the DOM?"

The DOM is the page structure.

Think of it as a tree of page elements:

- button
- link
- text block
- input box

A DOM-based agent reads that structure as text.
It does not need to look at pixels for every step.

### "What is vision mode?"

Vision mode means the model also looks at screenshots.

This helps when the page layout matters more than the page structure.
It is useful, but more expensive.

### "Why use an LLM for the daily briefing at all?"

Because raw fetched data is not pleasant to read.
The model compresses and formats information for a human reader.

### "Why not use cloud for everything?"

Because the daily briefing can work well with a local model.
Using local for that part saves cost and keeps the simple daily path more independent.

### "Why not use local for everything?"

Because the browser task path is harder.
On weaker hardware, local browser control becomes too slow and less reliable.

## Practical Reading Order For A New Coding Agent

Read these files in this order:

1. `first_principles_pipeline.md`
2. `AGENT_NOTES.md`
3. `intro_project.md`
4. `config.yaml`
5. `cli.py`
6. the specific `src/...` file you need to edit

## Final Mental Model

The project is easiest to understand like this:

- `cli.py` chooses the path
- fetchers get raw data
- `llm.py` turns raw data into readable text
- `output.py` stores it
- `telegram_sender.py` delivers it
- `scheduler.py` runs it on time
- `agent.py` handles browser tasks with strategy and fallback logic
- `extractors.py` is the fast path for simple browser tasks

That is the whole system.
