"""
BrowserUse agent — Phase 6 with smart DOM-first strategy.

Navigation strategy (controlled via config.yaml → browser section):
  strategy: "dom_first"   → try DOM-only (text model), fall back to vision on failure
  strategy: "vision"      → always use vision model (original behaviour)
  strategy: "dom_only"    → never use vision, DOM extraction only

DOM-first is the default and recommended strategy. It:
  1. Checks if Playwright selectors can extract the answer instantly (no LLM)
  2. Runs BrowserUse with use_vision=False and the fast text model
  3. Falls back to vision model only if DOM-only fails
  4. Optionally falls back to a cloud vision API if local vision also fails

This eliminates the vision bottleneck for most tasks while keeping vision
available as a fallback for genuinely visual pages.
"""
import asyncio
import logging
import re
from pathlib import Path
from src.config import get_config

logger = logging.getLogger(__name__)

RECORDINGS_DIR = Path(__file__).parent.parent / "results" / "recordings"


# ---------------------------------------------------------------------------
# Playwright quick-extract: instant, no LLM, 100% reliable for known patterns
# ---------------------------------------------------------------------------

async def _try_quick_extract(task: str, cfg: dict) -> str | None:
    """
    For well-known patterns (video links, search results, headlines),
    use Playwright selectors directly — no LLM inference needed.
    Returns extracted text or None if the pattern doesn't match.
    """
    from src.extractors import match_and_extract
    result = await match_and_extract(task, cfg)
    return result


# ---------------------------------------------------------------------------
# BrowserUse agent runner (DOM-only or vision)
# ---------------------------------------------------------------------------

async def _run_agent(task: str, cfg: dict, use_vision: bool) -> str:
    """Core agent runner — configurable vision on/off."""
    from browser_use import Agent, BrowserProfile
    from browser_use.llm.ollama.chat import ChatOllama as BrowserChatOllama

    ollama_cfg = get_config().get("ollama", {})

    # Pick model based on vision mode
    if use_vision:
        model = ollama_cfg.get("vision_model", "qwen3-vl:4b")
    else:
        model = ollama_cfg.get("text_model", "qwen3:4b")

    ollama_options = {
        "num_ctx":     ollama_cfg.get("num_ctx", 4096),
        "num_batch":   cfg.get("num_batch", 128),
        "low_vram":    cfg.get("low_vram", True),
        "temperature": cfg.get("temperature", 0.0),
    }
    if cfg.get("num_gpu") is not None:
        ollama_options["num_gpu"] = cfg["num_gpu"]

    timeout_s = float(cfg.get("task_timeout", 180))

    llm = BrowserChatOllama(
        model=model,
        host=ollama_cfg.get("base_url", "http://localhost:11434"),
        timeout=timeout_s,
        ollama_options=ollama_options,
    )

    headless   = cfg.get("headless", False)
    demo_mode  = cfg.get("demo_mode", True) and not headless
    record_video_dir = None

    if cfg.get("record_video", False) and not headless:
        RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
        record_video_dir = RECORDINGS_DIR

    profile = BrowserProfile(
        headless=headless,
        demo_mode=demo_mode,
        record_video_dir=record_video_dir,
    )

    w = cfg.get("screenshot_width", 800)
    h = cfg.get("screenshot_height", 600)

    mode_label = "vision" if use_vision else "DOM-only"
    logger.info(f"Browser task [{mode_label}] model={model}: {task!r}")

    agent = Agent(
        task=task,
        llm=llm,
        browser_profile=profile,
        use_vision=use_vision,
        use_thinking=cfg.get("use_thinking", False),
        use_judge=cfg.get("use_judge", False),
        enable_planning=cfg.get("enable_planning", False),
        max_actions_per_step=cfg.get("max_actions_per_step", 3),
        max_failures=cfg.get("max_failures", 3),
        llm_screenshot_size=(w, h),
    )

    history = await asyncio.wait_for(agent.run(), timeout=timeout_s)
    result = history.final_result()
    return result if result else ""


# ---------------------------------------------------------------------------
# Cloud vision fallback (optional — requires API key in .env)
# ---------------------------------------------------------------------------

async def _run_cloud_vision(task: str, cfg: dict) -> str | None:
    """
    Optional fallback: use a cloud vision API for tasks that need
    strong visual understanding. Requires GOOGLE_API_KEY in .env.
    Returns None if cloud is not configured.
    """
    import os
    api_key = os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        return None

    cloud_cfg = cfg.get("cloud_fallback", {})
    if not cloud_cfg.get("enabled", False):
        return None

    try:
        from langchain_google_genai import ChatGoogleGenerativeAI
        from browser_use import Agent, BrowserProfile

        model_name = cloud_cfg.get("model", "gemini-2.0-flash")
        llm = ChatGoogleGenerativeAI(
            model=model_name,
            google_api_key=api_key,
            temperature=0.0,
        )

        headless = cfg.get("headless", False)
        demo_mode = cfg.get("demo_mode", True) and not headless
        profile = BrowserProfile(headless=headless, demo_mode=demo_mode)
        timeout_s = float(cloud_cfg.get("timeout", 240))

        logger.info(f"Browser task [cloud:{model_name}]: {task!r}")

        agent = Agent(
            task=task,
            llm=llm,
            browser_profile=profile,
            use_vision=True,
            max_actions_per_step=cfg.get("max_actions_per_step", 3),
            max_failures=cfg.get("max_failures", 3),
        )

        history = await asyncio.wait_for(agent.run(), timeout=timeout_s)
        result = history.final_result()
        return result if result else ""
    except ImportError:
        logger.warning("langchain-google-genai not installed — skipping cloud fallback")
        return None
    except Exception as e:
        logger.error(f"Cloud vision fallback failed: {e}")
        return None


# ---------------------------------------------------------------------------
# Main orchestrator: DOM-first strategy
# ---------------------------------------------------------------------------

async def _run(task: str, cfg: dict) -> str:
    """
    Smart execution strategy:
      1. Quick-extract via Playwright selectors (instant, no LLM)
      2. DOM-only agent with text model (fast, works for most tasks)
      3. Vision agent with local vision model (slower, for visual pages)
      4. Cloud vision fallback (optional, for complex visual tasks)
    """
    strategy = cfg.get("strategy", "dom_first")

    # --- Step 1: Quick extract (Playwright selectors, no LLM) ---
    # Skipped when skip_quick_extract is true — so you always get the
    # visual Chrome window + demo panel experience.
    if strategy in ("dom_first", "dom_only") and not cfg.get("skip_quick_extract", False):
        try:
            result = await _try_quick_extract(task, cfg)
            if result:
                logger.info("Quick-extract succeeded — no LLM needed")
                return result
        except Exception as e:
            logger.debug(f"Quick-extract not applicable: {e}")

    # --- Step 2: DOM-only agent (text model, fast) ---
    if strategy in ("dom_first", "dom_only"):
        try:
            result = await _run_agent(task, cfg, use_vision=False)
            if result:
                return result
            logger.warning("DOM-only agent returned empty result")
        except asyncio.TimeoutError:
            logger.warning("DOM-only agent timed out")
        except Exception as e:
            logger.warning(f"DOM-only agent failed: {e}")

        if strategy == "dom_only":
            return "DOM-only mode: task could not be completed without vision."

    # --- Step 3: Vision agent (local vision model) ---
    if strategy in ("dom_first", "vision"):
        try:
            logger.info("Falling back to vision model...")
            result = await _run_agent(task, cfg, use_vision=True)
            if result:
                return result
            logger.warning("Vision agent returned empty result")
        except asyncio.TimeoutError:
            logger.warning("Vision agent timed out")
        except Exception as e:
            logger.warning(f"Vision agent failed: {e}")

    # --- Step 4: Cloud vision fallback (optional) ---
    if cfg.get("cloud_fallback", {}).get("enabled", False):
        logger.info("Falling back to cloud vision API...")
        result = await _run_cloud_vision(task, cfg)
        if result:
            return result

    return "Task could not be completed. All strategies exhausted."


def run_browser_task(task: str) -> str:
    """Synchronous entry point — bridges asyncio for the CLI."""
    browser_cfg = get_config().get("browser", {})
    return asyncio.run(_run(task, browser_cfg))
