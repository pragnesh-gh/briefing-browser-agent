"""
BrowserUse agent — Phase 6 with cloud-primary strategy.

Navigation strategy (controlled via config.yaml → browser section):
  strategy: "cloud"      → Gemini Flash (primary), local DOM fallback (default)
  strategy: "grok"       → xAI Grok (primary), local DOM fallback
  strategy: "local"      → local models only (offline mode, no API needed)
  strategy: "vision"     → local vision model only (original behaviour)

Cloud-primary is the default. It:
  1. Runs BrowserUse with Gemini Flash (fast, strong vision, free tier)
  2. Falls back to local DOM-only agent if cloud is unavailable
  3. Opens Chrome with demo panel so you always watch the agent navigate
  4. Auto-handles cookie banners via built-in browser extensions
"""
import asyncio
import logging
import os
from pathlib import Path
from src.config import get_config

logger = logging.getLogger(__name__)

RECORDINGS_DIR = Path(__file__).parent.parent / "results" / "recordings"


# ---------------------------------------------------------------------------
# Browser profile (shared across all tiers)
# ---------------------------------------------------------------------------

def _make_profile(cfg: dict):
    """Build a BrowserProfile with visual settings from config."""
    from browser_use import BrowserProfile

    headless = cfg.get("headless", False)
    demo_mode = cfg.get("demo_mode", True) and not headless
    record_video_dir = None

    if cfg.get("record_video", False) and not headless:
        RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
        record_video_dir = RECORDINGS_DIR

    return BrowserProfile(
        headless=headless,
        demo_mode=demo_mode,
        record_video_dir=record_video_dir,
        # Auto-dismiss cookie banners + block ads + clean URLs
        enable_default_extensions=True,
    )


# ---------------------------------------------------------------------------
# Cloud agent (Gemini Flash — primary)
# ---------------------------------------------------------------------------

async def _run_cloud(task: str, cfg: dict) -> str:
    """
    Run BrowserUse with Gemini Flash via BrowserUse's native Google adapter.
    Fast, strong vision, free tier. Requires GOOGLE_API_KEY in .env.
    """
    api_key = os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        logger.warning("GOOGLE_API_KEY not set — cannot use cloud strategy")
        return ""

    cloud_cfg = cfg.get("cloud", {})

    try:
        from browser_use.llm.google.chat import ChatGoogle
        from browser_use import Agent

        model_name = cloud_cfg.get("model", "gemini-2.0-flash")
        llm = ChatGoogle(
            model=model_name,
            api_key=api_key,
            temperature=0.0,
        )

        profile = _make_profile(cfg)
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

    except ImportError as e:
        logger.warning(f"Google dependencies not available: {e}")
        return ""
    except Exception as e:
        logger.error(f"Cloud agent failed: {e}")
        return ""


# ---------------------------------------------------------------------------
# Grok agent (xAI — OpenAI-compatible)
# ---------------------------------------------------------------------------

async def _run_grok(task: str, cfg: dict) -> str:
    """
    Run BrowserUse with xAI Grok via OpenAI-compatible API.
    $25 free credits on signup, vision support. Requires XAI_API_KEY in .env.
    """
    api_key = os.environ.get("XAI_API_KEY")
    if not api_key:
        logger.warning("XAI_API_KEY not set — cannot use grok strategy")
        return ""

    grok_cfg = cfg.get("grok", {})

    try:
        from browser_use.llm.openai.like import ChatOpenAILike
        from browser_use import Agent

        model_name = grok_cfg.get("model", "grok-4-1-fast-reasoning")
        llm = ChatOpenAILike(
            model=model_name,
            api_key=api_key,
            base_url="https://api.x.ai/v1",
            temperature=0.0,
        )

        profile = _make_profile(cfg)
        timeout_s = float(grok_cfg.get("timeout", 240))

        logger.info(f"Browser task [grok:{model_name}]: {task!r}")

        agent = Agent(
            task=task,
            llm=llm,
            browser_profile=profile,
            use_vision=grok_cfg.get("use_vision", True),
            max_actions_per_step=cfg.get("max_actions_per_step", 3),
            max_failures=cfg.get("max_failures", 3),
        )

        history = await asyncio.wait_for(agent.run(), timeout=timeout_s)
        result = history.final_result()
        return result if result else ""

    except ImportError as e:
        logger.warning(f"OpenAI SDK not available: {e}")
        return ""
    except Exception as e:
        logger.error(f"Grok agent failed: {e}")
        return ""


# ---------------------------------------------------------------------------
# Local agent (Ollama — DOM-only or vision)
# ---------------------------------------------------------------------------

async def _run_local(task: str, cfg: dict, use_vision: bool = False) -> str:
    """Run BrowserUse with a local Ollama model."""
    from browser_use import Agent
    from browser_use.llm.ollama.chat import ChatOllama as BrowserChatOllama

    ollama_cfg = get_config().get("ollama", {})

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

    profile = _make_profile(cfg)
    w = cfg.get("screenshot_width", 800)
    h = cfg.get("screenshot_height", 600)

    mode_label = "local-vision" if use_vision else "local-DOM"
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
# Playwright quick-extract (instant, no LLM)
# ---------------------------------------------------------------------------

async def _try_quick_extract(task: str, cfg: dict) -> str | None:
    """Use Playwright selectors for known patterns. No LLM needed."""
    from src.extractors import match_and_extract
    return await match_and_extract(task, cfg)


# ---------------------------------------------------------------------------
# Main orchestrator
# ---------------------------------------------------------------------------

async def _run(task: str, cfg: dict) -> str:
    """
    Execution strategy based on config:

      "cloud" (default):
        1. Gemini Flash with vision (fast, reliable, free tier)
        2. Local DOM-only fallback (if cloud unavailable)

      "grok":
        1. xAI Grok with vision ($25 free credits, OpenAI-compatible)
        2. Local DOM-only fallback (if Grok unavailable)

      "local":
        1. Quick-extract via Playwright (if skip_quick_extract is false)
        2. Local DOM-only agent (text model)
        3. Local vision agent (vision model)

      "vision":
        1. Local vision model directly
    """
    strategy = cfg.get("strategy", "cloud")

    # ========================
    # CLOUD strategy (default)
    # ========================
    if strategy == "cloud":
        # --- Try cloud first ---
        try:
            result = await _run_cloud(task, cfg)
            if result:
                return result
            logger.warning("Cloud agent returned empty result")
        except asyncio.TimeoutError:
            logger.warning("Cloud agent timed out")
        except Exception as e:
            logger.warning(f"Cloud agent failed: {e}")

        # --- Fall back to local DOM-only ---
        logger.info("Falling back to local DOM-only agent...")
        try:
            result = await _run_local(task, cfg, use_vision=False)
            if result:
                return result
        except asyncio.TimeoutError:
            logger.warning("Local DOM-only agent timed out")
        except Exception as e:
            logger.warning(f"Local DOM-only agent failed: {e}")

        return "Task could not be completed. Cloud and local fallback both failed."

    # ========================
    # GROK strategy (xAI)
    # ========================
    elif strategy == "grok":
        # --- Try Grok first ---
        try:
            result = await _run_grok(task, cfg)
            if result:
                return result
            logger.warning("Grok agent returned empty result")
        except asyncio.TimeoutError:
            logger.warning("Grok agent timed out")
        except Exception as e:
            logger.warning(f"Grok agent failed: {e}")

        # --- Fall back to local DOM-only ---
        logger.info("Falling back to local DOM-only agent...")
        try:
            result = await _run_local(task, cfg, use_vision=False)
            if result:
                return result
        except asyncio.TimeoutError:
            logger.warning("Local DOM-only agent timed out")
        except Exception as e:
            logger.warning(f"Local DOM-only agent failed: {e}")

        return "Task could not be completed. Grok and local fallback both failed."

    # ========================
    # LOCAL strategy (offline)
    # ========================
    elif strategy == "local":
        # --- Quick extract (optional) ---
        if not cfg.get("skip_quick_extract", False):
            try:
                result = await _try_quick_extract(task, cfg)
                if result:
                    logger.info("Quick-extract succeeded — no LLM needed")
                    return result
            except Exception as e:
                logger.debug(f"Quick-extract not applicable: {e}")

        # --- DOM-only agent ---
        try:
            result = await _run_local(task, cfg, use_vision=False)
            if result:
                return result
            logger.warning("Local DOM-only agent returned empty result")
        except asyncio.TimeoutError:
            logger.warning("Local DOM-only agent timed out")
        except Exception as e:
            logger.warning(f"Local DOM-only agent failed: {e}")

        # --- Vision fallback ---
        try:
            logger.info("Falling back to local vision model...")
            result = await _run_local(task, cfg, use_vision=True)
            if result:
                return result
        except asyncio.TimeoutError:
            logger.warning("Local vision agent timed out")
        except Exception as e:
            logger.warning(f"Local vision agent failed: {e}")

        return "Task could not be completed locally. Consider switching to cloud strategy."

    # ========================
    # VISION strategy (legacy)
    # ========================
    elif strategy == "vision":
        try:
            result = await _run_local(task, cfg, use_vision=True)
            if result:
                return result
        except asyncio.TimeoutError:
            logger.warning("Vision agent timed out")
        except Exception as e:
            logger.warning(f"Vision agent failed: {e}")

        return "Vision agent failed. Consider switching to cloud strategy."

    else:
        return f"Unknown strategy: {strategy!r}. Use: cloud | grok | local | vision"


def run_browser_task(task: str) -> str:
    """Synchronous entry point — bridges asyncio for the CLI."""
    browser_cfg = get_config().get("browser", {})
    return asyncio.run(_run(task, browser_cfg))
