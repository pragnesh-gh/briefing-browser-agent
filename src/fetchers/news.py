import logging
import feedparser
from datetime import datetime, timezone
from typing import Optional

logger = logging.getLogger(__name__)

DEFAULT_SOURCES = [
    {"name": "TechCrunch AI", "url": "https://techcrunch.com/category/artificial-intelligence/feed/"},
    {"name": "The Verge AI",  "url": "https://www.theverge.com/ai-artificial-intelligence/rss/index.xml"},
    {"name": "VentureBeat AI","url": "https://venturebeat.com/category/ai/feed/"},
]


def _is_duplicate(title: str, seen: list, threshold: float = 0.6) -> bool:
    words = set(title.lower().split())
    for s in seen:
        s_words = set(s.lower().split())
        if not words or not s_words:
            continue
        overlap = len(words & s_words) / max(len(words), len(s_words))
        if overlap >= threshold:
            return True
    return False


def fetch_news(sources: Optional[list] = None, max_per_source: int = 3) -> list:
    if sources is None:
        sources = DEFAULT_SOURCES

    items = []
    seen_titles = []

    for source in sources:
        try:
            feed = feedparser.parse(source["url"])
            if feed.bozo and not feed.entries:
                logger.warning(f"Could not parse feed from {source['name']}")
                continue

            count = 0
            for entry in feed.entries:
                if count >= max_per_source:
                    break

                title = entry.get("title", "").strip()
                if not title or _is_duplicate(title, seen_titles):
                    continue

                seen_titles.append(title)
                items.append({
                    "title": title,
                    "url": entry.get("link", ""),
                    "source": source["name"],
                    "published": entry.get("published", datetime.now(timezone.utc).isoformat()),
                    "summary": entry.get("summary", "")[:500],
                })
                count += 1

        except Exception as e:
            logger.warning(f"Error fetching {source['name']}: {e}")
            continue

    return items
