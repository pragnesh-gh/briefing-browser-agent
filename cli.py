import logging
import sys
from pathlib import Path

import click
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler()],
)

# Ensure src/ is importable
sys.path.insert(0, str(Path(__file__).parent))

from src.config import get_config


# ---------------------------------------------------------------------------
# Core pipeline
# ---------------------------------------------------------------------------

def _run_pipeline(dry_run: bool = False):
    from src.fetchers.currency import fetch_currency
    from src.fetchers.news import fetch_news
    from src.llm import summarize_news, format_briefing
    from src.output import save_results

    cfg = get_config()

    click.echo("Fetching currency...")
    currency = fetch_currency(
        base=cfg["currency"]["base"],
        target=cfg["currency"]["target"],
    )
    click.echo(f"   {currency['base']}/{currency['target']} = {currency['rate']}")

    click.echo("Fetching news...")
    news = fetch_news(
        sources=cfg["news"].get("sources"),
        max_per_source=cfg["news"].get("max_per_source", 3),
    )
    click.echo(f"   {len(news)} articles collected")

    click.echo("Summarising with LLM...")
    summary = summarize_news(news)

    click.echo("Formatting briefing...")
    briefing = format_briefing(currency, summary)

    if dry_run:
        click.echo("\n" + "-" * 50)
        click.echo(briefing)
        click.echo("-" * 50)
        click.echo("\n[dry-run] Telegram send skipped.")
        return

    click.echo("Saving results...")
    save_results(currency, news, briefing)

    click.echo("Sending to Telegram...")
    from src.telegram_sender import send_briefing
    send_briefing(briefing)

    click.echo("Done!")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

@click.group()
def cli():
    """Daily Briefing Agent -- delivers your morning briefing via Telegram."""


@cli.command()
@click.option(
    "--task",
    default="all",
    help="Task to run: all | currency | news | browser:<goal>",
    show_default=True,
)
@click.option(
    "--dry-run",
    is_flag=True,
    help="Print output to console only -- skip Telegram and file saving.",
)
@click.option(
    "--strategy",
    type=click.Choice(["cloud", "grok", "local", "vision"], case_sensitive=False),
    default=None,
    help="Override browser strategy: cloud (Gemini), grok (xAI), local (offline), vision (local vision).",
)
def run(task, dry_run, strategy):
    """Run the briefing agent immediately (one-shot)."""
    if task == "all":
        _run_pipeline(dry_run=dry_run)

    elif task == "currency":
        from src.fetchers.currency import fetch_currency
        cfg = get_config()
        result = fetch_currency(cfg["currency"]["base"], cfg["currency"]["target"])
        click.echo(result)

    elif task == "news":
        from src.fetchers.news import fetch_news
        cfg = get_config()
        items = fetch_news(
            sources=cfg["news"].get("sources"),
            max_per_source=cfg["news"].get("max_per_source", 3),
        )
        for item in items:
            click.echo(f"[{item['source']}] {item['title']}")

    elif task.startswith("browser:"):
        goal = task[len("browser:"):]
        from src.agent import run_browser_task
        from src.config import get_config as _gc

        # Apply strategy override if provided
        if strategy:
            _gc().setdefault("browser", {})["strategy"] = strategy

        browser_cfg = _gc().get("browser", {})
        strat = browser_cfg.get("strategy", "cloud")
        click.echo(f"Browser task: {goal!r}")
        click.echo(f"   Strategy: {strat}")
        click.echo(f"   (Browser window will open so you can watch the agent)\n")
        result = run_browser_task(goal)
        click.echo(f"\nResult:\n{result}")

    else:
        click.echo(f"Unknown task: {task!r}. Use: all | currency | news | browser:<goal>")
        sys.exit(1)


@cli.command()
@click.option("--time", "time_str", default=None, help="Override schedule time (HH:MM, 24h)")
def schedule(time_str):
    """Start the daily scheduler (blocks -- runs briefing at configured time each day)."""
    cfg = get_config()
    sched_cfg = cfg.get("schedule", {})
    run_time = time_str or sched_cfg.get("time", "07:00")
    tz = sched_cfg.get("timezone", "Asia/Kolkata")

    from src.scheduler import start_scheduler
    start_scheduler(lambda: _run_pipeline(dry_run=False), time_str=run_time, timezone=tz)


@cli.command()
def status():
    """Show the last recorded run from history."""
    from src.output import load_last_run
    last = load_last_run()
    if not last:
        click.echo("No runs recorded yet. Run `python cli.py run` first.")
        return
    click.echo(f"Last run  : {last['date']}")
    click.echo(f"Status    : {last['status']}")
    click.echo(f"EUR/INR   : {last.get('currency_rate', 'N/A')}")
    click.echo(f"Articles  : {last.get('news_count', 'N/A')}")


if __name__ == "__main__":
    cli()
