import logging
from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage, SystemMessage
from src.config import get_config

logger = logging.getLogger(__name__)


def _get_llm(vision: bool = False) -> ChatOllama:
    """
    Return a ChatOllama instance configured for text or vision.

    Hybrid routing:
      - vision=False → text_model (qwen3:4b) — fast, used for summarisation,
        formatting, and DOM-based browser navigation
      - vision=True  → vision_model (qwen3-vl:4b) — slower, used only when
        DOM-only navigation fails and visual understanding is needed
    """
    cfg = get_config().get("ollama", {})
    browser_cfg = get_config().get("browser", {})
    model = cfg.get("vision_model" if vision else "text_model", "qwen3:4b")
    return ChatOllama(
        model=model,
        num_ctx=cfg.get("num_ctx", 4096),
        base_url=cfg.get("base_url", "http://localhost:11434"),
        num_gpu=browser_cfg.get("num_gpu", 999),
        num_batch=browser_cfg.get("num_batch", 128),
        temperature=0.3,
    )


def summarize_news(news_items: list) -> str:
    if not news_items:
        return "No news items available."

    items_text = "\n".join(
        f"- [{item['source']}] {item['title']}: {item['summary'][:200]}"
        for item in news_items
    )

    messages = [
        SystemMessage(content=(
            "You are a concise AI news summariser. Summarise the following headlines "
            "into 3-5 bullet points, one clear sentence each. "
            "Focus on the most significant developments. Use plain text only, no markdown."
        )),
        HumanMessage(content=f"News items:\n{items_text}"),
    ]

    try:
        response = _get_llm().invoke(messages)
        return response.content.strip()
    except Exception as e:
        logger.error(f"LLM summarisation failed: {e}")
        return "\n".join(f"- {item['title']}" for item in news_items[:5])


def format_briefing(currency_data: dict, news_summary: str) -> str:
    rate = currency_data.get("rate", "N/A")
    base = currency_data.get("base", "EUR")
    target = currency_data.get("target", "INR")
    timestamp = currency_data.get("timestamp", "")

    messages = [
        SystemMessage(content=(
            "You are a personal briefing formatter for Telegram. "
            "Create a clean morning briefing using Telegram Markdown: "
            "*bold* for section headers, - for bullet points, no HTML tags. "
            "Keep it under 800 words and friendly in tone."
        )),
        HumanMessage(content=(
            f"Currency: 1 {base} = {rate} {target} (as of {timestamp})\n\n"
            f"AI News Summary:\n{news_summary}"
        )),
    ]

    try:
        response = _get_llm().invoke(messages)
        return response.content.strip()
    except Exception as e:
        logger.error(f"LLM formatting failed: {e}")
        return (
            f"*Good morning!*\n\n"
            f"*Currency*\n1 {base} = {rate} {target}\n\n"
            f"*AI News*\n{news_summary}"
        )
