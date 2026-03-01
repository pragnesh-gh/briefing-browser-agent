"""
Playwright quick-extractors — instant results, no LLM needed.

These functions use Playwright selectors to extract structured data
from well-known page patterns (Google search results, YouTube links,
news headlines, etc.). They bypass the LLM entirely, giving:
  - Zero latency (no model inference)
  - 100% reliability (CSS selectors, not visual guessing)
  - Zero VRAM usage

The match_and_extract() function is the entry point. It pattern-matches
the task description to choose the right extractor, then navigates
and scrapes using Playwright directly.
"""
import asyncio
import logging
import re
from urllib.parse import quote_plus

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Task pattern matchers
# ---------------------------------------------------------------------------

_PATTERNS = {
    "video_search": re.compile(
        r"(?:search|find|look\s+(?:up|for)|get)\b.*\b(?:video|demo|tutorial|clip|youtube)",
        re.IGNORECASE,
    ),
    "google_search": re.compile(
        r"(?:search|google|look\s+up)\b.*\b(?:result|link|top\s+\d|first\s+\d)",
        re.IGNORECASE,
    ),
    "headline_extract": re.compile(
        r"(?:get|return|extract|find|what)\b.*\b(?:headline|title|top\s+story|breaking)",
        re.IGNORECASE,
    ),
}


def _classify_task(task: str) -> str | None:
    """Return the pattern name if the task matches a known quick-extract pattern."""
    for name, pattern in _PATTERNS.items():
        if pattern.search(task):
            return name
    return None


def _extract_search_query(task: str) -> str:
    """Pull the core search query out of a natural-language task description."""
    # Remove common instruction prefixes
    cleaned = re.sub(
        r"^(?:go to google\.?com and |search (?:for|google for) |find |look up |get )",
        "",
        task,
        flags=re.IGNORECASE,
    )
    # Remove trailing instruction suffixes
    cleaned = re.sub(
        r"\s+(?:and return|and give|and show|and extract|and get).*$",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    return cleaned.strip().strip('"').strip("'")


def _extract_url(task: str) -> str | None:
    """Extract a URL from the task if one is mentioned."""
    match = re.search(r"https?://[^\s\"']+", task)
    if match:
        return match.group(0)
    # Handle "go to example.com" patterns
    match = re.search(r"(?:go to|visit|open|navigate to)\s+([\w.-]+\.(?:com|org|net|io|co|news|ai)\b[^\s]*)", task, re.IGNORECASE)
    if match:
        return f"https://{match.group(1)}"
    return None


# ---------------------------------------------------------------------------
# Extractors
# ---------------------------------------------------------------------------

async def _extract_video_results(page, query: str, max_results: int = 5) -> str:
    """Search Google for videos and extract YouTube links."""
    url = f"https://www.google.com/search?q={quote_plus(query + ' video')}&tbm=vid"
    await page.goto(url, wait_until="domcontentloaded", timeout=15000)
    await page.wait_for_timeout(2000)  # let results render

    results = []

    # Google video search results: links containing youtube.com or video hosts
    links = await page.query_selector_all("a[href]")
    seen_urls = set()
    for link in links:
        href = await link.get_attribute("href")
        if not href:
            continue
        # Extract YouTube watch URLs
        if "youtube.com/watch" in href or "youtu.be/" in href:
            # Clean Google redirect URLs
            if "/url?q=" in href:
                href = href.split("/url?q=")[1].split("&")[0]
            if href in seen_urls:
                continue
            seen_urls.add(href)
            # Try to get the title
            title = await link.inner_text()
            title = title.strip()[:120] if title else "Untitled"
            results.append(f"- {title}\n  {href}")
            if len(results) >= max_results:
                break

    if not results:
        # Fallback: try regular search for YouTube links
        url2 = f"https://www.google.com/search?q={quote_plus(query + ' site:youtube.com')}"
        await page.goto(url2, wait_until="domcontentloaded", timeout=15000)
        await page.wait_for_timeout(2000)
        links = await page.query_selector_all("a[href*='youtube.com/watch']")
        for link in links:
            href = await link.get_attribute("href")
            if href and href not in seen_urls:
                seen_urls.add(href)
                title = await link.inner_text()
                title = title.strip()[:120] if title else "Untitled"
                results.append(f"- {title}\n  {href}")
                if len(results) >= max_results:
                    break

    if results:
        return f"Found {len(results)} video result(s):\n\n" + "\n\n".join(results)
    return ""


async def _extract_search_results(page, query: str, max_results: int = 5) -> str:
    """Search Google and extract top result links and titles."""
    url = f"https://www.google.com/search?q={quote_plus(query)}"
    await page.goto(url, wait_until="domcontentloaded", timeout=15000)
    await page.wait_for_timeout(2000)

    results = []
    # Google search result containers
    headings = await page.query_selector_all("h3")
    for h3 in headings:
        title = await h3.inner_text()
        if not title or not title.strip():
            continue
        # Walk up to find the parent <a> tag
        parent = await h3.evaluate_handle("el => el.closest('a')")
        href = await parent.get_attribute("href") if parent else None
        if href and href.startswith("http"):
            results.append(f"- {title.strip()}\n  {href}")
            if len(results) >= max_results:
                break

    if results:
        return f"Top {len(results)} search result(s) for '{query}':\n\n" + "\n\n".join(results)
    return ""


async def _extract_headlines(page, site_url: str, max_results: int = 5) -> str:
    """Navigate to a site and extract headline text."""
    await page.goto(site_url, wait_until="domcontentloaded", timeout=15000)
    await page.wait_for_timeout(2000)

    results = []
    # Try common headline selectors in priority order
    selectors = [
        "h1", "h2", "h3",
        "[class*='headline']", "[class*='title']",
        "article h2", "article h3",
        ".story-title", ".post-title",
    ]
    seen = set()
    for selector in selectors:
        elements = await page.query_selector_all(selector)
        for el in elements:
            text = await el.inner_text()
            text = text.strip()
            if text and len(text) > 10 and text not in seen:
                seen.add(text)
                results.append(f"- {text[:150]}")
                if len(results) >= max_results:
                    break
        if len(results) >= max_results:
            break

    if results:
        return f"Headlines from {site_url}:\n\n" + "\n".join(results)
    return ""


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

async def match_and_extract(task: str, cfg: dict) -> str | None:
    """
    If the task matches a known pattern, extract data using Playwright
    selectors. Returns the result string or None if no pattern matches.
    """
    pattern = _classify_task(task)
    if not pattern:
        return None

    from playwright.async_api import async_playwright

    headless = cfg.get("headless", False)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless)
        page = await browser.new_page()

        try:
            if pattern == "video_search":
                query = _extract_search_query(task)
                if query:
                    result = await _extract_video_results(page, query)
                    return result or None

            elif pattern == "google_search":
                query = _extract_search_query(task)
                if query:
                    result = await _extract_search_results(page, query)
                    return result or None

            elif pattern == "headline_extract":
                url = _extract_url(task)
                if url:
                    result = await _extract_headlines(page, url)
                    return result or None

        except Exception as e:
            logger.debug(f"Quick-extract failed for pattern '{pattern}': {e}")
            return None
        finally:
            await browser.close()

    return None
