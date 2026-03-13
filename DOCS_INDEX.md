# Docs Index

Use this file to decide which project document to read first.

## Fast Routing

If your question is "What is this project?" read:

- `README.md`

If your question is "I need the shortest useful coding handoff" read:

- `AGENT_NOTES.md`

If your question is "I need the full file-by-file agent handoff" read:

- `intro_project.md`

If your question is "Explain the whole system simply from the ground up" read:

- `first_principles_pipeline.md`

If your question is "Why were these technical decisions made?" read:

- `ARCHITECTURE_DECISIONS.md`

If your question is "What was planned and what phase is this from?" read:

- `PLAN.md`

## Best Doc By Task

For onboarding a new coding agent:

- `AGENT_NOTES.md`
- then `intro_project.md`

For understanding the runtime flow:

- `first_principles_pipeline.md`
- then `cli.py`

For changing config safely:

- `intro_project.md`
- `config.yaml`

For changing the daily briefing pipeline:

- `first_principles_pipeline.md`
- `intro_project.md`
- `cli.py`
- relevant file in `src/fetchers/`, `src/llm.py`, `src/output.py`, or `src/telegram_sender.py`

For changing browser behavior:

- `AGENT_NOTES.md`
- `intro_project.md`
- `ARCHITECTURE_DECISIONS.md`
- `src/agent.py`
- `src/extractors.py`

For checking whether a statement in the docs is historical or current:

- `intro_project.md` for current code behavior
- `ARCHITECTURE_DECISIONS.md` for design history

## Suggested Reading Order

For a brand new agent:

1. `DOCS_INDEX.md`
2. `AGENT_NOTES.md`
3. `first_principles_pipeline.md`
4. `intro_project.md`
5. `config.yaml`
6. `cli.py`

## Rule Of Thumb

- Read `README.md` if the audience is a user.
- Read `AGENT_NOTES.md` if you need speed.
- Read `intro_project.md` if you need accuracy.
- Read `first_principles_pipeline.md` if the system feels confusing.
- Read `ARCHITECTURE_DECISIONS.md` if you need tradeoffs and history.
