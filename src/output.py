import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

RESULTS_DIR = Path(__file__).parent.parent / "results"


def save_results(currency_data: dict, news_items: list, briefing: str):
    RESULTS_DIR.mkdir(exist_ok=True)
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    # Raw JSON
    json_path = RESULTS_DIR / f"{date_str}.json"
    json_path.write_text(
        json.dumps(
            {"date": date_str, "currency": currency_data, "news": news_items, "briefing": briefing},
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    logger.info(f"Saved JSON → {json_path}")

    # Formatted Markdown
    md_path = RESULTS_DIR / f"{date_str}.md"
    md_path.write_text(briefing, encoding="utf-8")
    logger.info(f"Saved Markdown → {md_path}")

    # Rolling history log
    history_path = RESULTS_DIR / "history.json"
    history = []
    if history_path.exists():
        try:
            history = json.loads(history_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            history = []

    history.append({
        "date": date_str,
        "currency_rate": currency_data.get("rate"),
        "news_count": len(news_items),
        "status": "success",
    })
    history_path.write_text(json.dumps(history, indent=2), encoding="utf-8")
    logger.info("History updated.")


def load_last_run() -> Optional[dict]:
    history_path = RESULTS_DIR / "history.json"
    if not history_path.exists():
        return None
    try:
        history = json.loads(history_path.read_text(encoding="utf-8"))
        return history[-1] if history else None
    except Exception:
        return None
