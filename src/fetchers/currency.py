import logging
import requests
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

PRIMARY_URL = "https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/{base}.json"
FALLBACK_URL = "https://open.er-api.com/v6/latest/{base}"


def fetch_currency(base: str = "EUR", target: str = "INR") -> dict:
    base_l = base.lower()
    target_l = target.lower()

    # Primary source
    try:
        url = PRIMARY_URL.format(base=base_l)
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        rate = data[base_l][target_l]
        return {
            "base": base.upper(),
            "target": target.upper(),
            "rate": round(rate, 4),
            "timestamp": data.get("date", datetime.now(timezone.utc).isoformat()),
        }
    except Exception as e:
        logger.warning(f"Primary currency source failed: {e}. Trying fallback.")

    # Fallback source
    try:
        url = FALLBACK_URL.format(base=base.upper())
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        rate = data["rates"][target.upper()]
        return {
            "base": base.upper(),
            "target": target.upper(),
            "rate": round(rate, 4),
            "timestamp": data.get("time_last_update_utc", datetime.now(timezone.utc).isoformat()),
        }
    except Exception as e:
        logger.error(f"Fallback currency source also failed: {e}")
        raise RuntimeError("Could not fetch currency data from any source.")
