"""Live time, weather, headlines, markets — shared by /home/glance and instant voice replies."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import subprocess
import sys
from datetime import datetime
from typing import Any, Dict, List

from app.agents.reasoning.fast_path import is_action_request
from app.services.http_client import get_http_client

logger = logging.getLogger(__name__)

_TIME_RE = re.compile(
    r"(?:what'?s?\s+)?(?:the\s+)?time(?:\s+is\s+it)?|"
    r"what\s+time\s+is\s+it|"
    r"current\s+time|"
    r"time\s+right\s+now|"
    r"exactly\s+right\s+now",
    re.I,
)
_WEATHER_RE = re.compile(
    r"\b(weather|temperature|forecast|rain|raining|cold|hot|warm|outside)\b",
    re.I,
)
_NEWS_RE = re.compile(
    r"\b(news|headlines?|bbc|latest\s+news|what'?s\s+in\s+the\s+news)\b",
    re.I,
)
# Do not treat app/search/reminder requests as passive "news" queries.
_TASK_RE = re.compile(
    r"\b(safari|open|launch|start|search|reminder|notes|calendar|maps|mail)\b",
    re.I,
)

def local_now() -> datetime:
    return datetime.now().astimezone()


def format_time(now: datetime | None = None) -> str:
    n = now or local_now()
    hour = n.strftime("%I").lstrip("0") or "12"
    return f"{n.strftime('%A, %B')} {n.day}, {n.year} at {hour}:{n.strftime('%M:%S %p')}"


_KEYBOARD_MASH = re.compile(
    r"\b(asdfghjkl|qwertyuiop|zxcvbnm|qwer|asdf|zxcv|hjkl|blahblah|lalala|aaaa+|bbbb+)\b",
    re.I,
)


def is_unclear_message(text: str) -> bool:
    """Gibberish / too short / not actionable — skip Ollama."""
    t = (text or "").strip()
    if _KEYBOARD_MASH.search(t):
        return True
    if len(t) < 2:
        return True
    if len(t) <= 4 and not re.search(r"[aeiouAEIOU]", t):
        return True
    letters = [c for c in t if c.isalpha()]
    if len(t) >= 10 and len(letters) / len(t) < 0.45:
        return True
    if re.search(r"(.)\1{5,}", t):
        return True
    words = re.findall(r"[a-zA-Z']+", t)
    if not words:
        return True
    if len(words) == 1 and len(words[0]) > 14:
        vowels = sum(1 for c in words[0].lower() if c in "aeiou")
        if vowels < 2:
            return True
    long_gibberish = sum(1 for w in words if len(w) > 2 and not re.search(r"[aeiouAEIOU]", w))
    if long_gibberish >= 2 and len(words) <= 4:
        return True
    return False


def unclear_instant_reply(text: str) -> str | None:
    if not is_unclear_message(text):
        return None
    return (
        "I didn't quite catch that — it sounded like noise or random words. "
        "Try again in a short, clear sentence."
    )


async def fetch_weather() -> str:
    try:
        client = get_http_client()
        w = await client.get(
            "https://wttr.in/?format=3",
            headers={"Accept-Language": "en"},
            timeout=8.0,
        )
        if w.status_code == 200:
            text = w.text.strip()
            if text and not text.startswith("<"):
                return text[:120]
    except Exception as exc:  # noqa: BLE001
        logger.debug("weather_fetch_failed", exc_info=exc)
    return "Weather unavailable"


async def fetch_weather_forecast(days: int = 3) -> List[Dict[str, str]]:
    out: List[Dict[str, str]] = []
    try:
        client = get_http_client()
        r = await client.get("https://wttr.in/?format=j1", timeout=10.0)
        if r.status_code != 200:
            return out
        data = json.loads(r.text)
        for block in (data.get("weather") or [])[:days]:
            desc = (block.get("hourly") or [{}])[0]
            out.append(
                {
                    "date": str(block.get("date", "")),
                    "summary": str(desc.get("weatherDesc", [{}])[0].get("value", "—")),
                    "min": f"{block.get('mintempC', '—')}°",
                    "max": f"{block.get('maxtempC', '—')}°",
                }
            )
    except Exception as exc:  # noqa: BLE001
        logger.debug("forecast_fetch_failed", exc_info=exc)
    return out


async def fetch_bbc_headlines(limit: int = 8) -> list[str]:
    headlines: list[str] = []
    try:
        client = get_http_client()
        r = await client.get("https://feeds.bbci.co.uk/news/world/rss.xml", timeout=6.0)
        if r.status_code == 200:
            for m in re.finditer(
                r"<item>.*?<title>(?:<!\[CDATA\[)?(.+?)(?:\]\]>)?</title>",
                r.text,
                re.S,
            ):
                title = m.group(1).strip()
                if title and title.lower() != "bbc news":
                    headlines.append(title[:200])
                if len(headlines) >= limit:
                    break
    except Exception as exc:  # noqa: BLE001
        logger.debug("headline_fetch_failed", exc_info=exc)
    return headlines


async def fetch_bbc_headline() -> str:
    items = await fetch_bbc_headlines(1)
    return items[0] if items else ""


async def fetch_market() -> Dict[str, Any]:
    """S&P 500 quote — Yahoo chart API (works with browser User-Agent)."""
    empty: Dict[str, Any] = {
        "symbol": "^GSPC",
        "name": "S&P 500",
        "price": None,
        "change_pct": None,
        "label": "",
    }
    try:
        client = get_http_client()
        r = await client.get(
            "https://query1.finance.yahoo.com/v8/finance/chart/%5EGSPC",
            params={"interval": "1d", "range": "1d"},
            timeout=8.0,
        )
        if r.status_code != 200:
            return empty
        body = r.json()
        result = (body.get("chart") or {}).get("result") or []
        if not result:
            return empty
        meta = result[0].get("meta") or {}
        price = meta.get("regularMarketPrice")
        prev = meta.get("chartPreviousClose") or meta.get("previousClose")
        if price is None:
            return empty
        chg_pct = None
        if prev and prev != 0:
            chg_pct = ((float(price) - float(prev)) / float(prev)) * 100
        label = f"{float(price):,.2f}"
        if chg_pct is not None:
            sign = "+" if chg_pct >= 0 else ""
            label = f"{label} {sign}{chg_pct:.2f}%"
        return {
            "symbol": "^GSPC",
            "name": "S&P 500",
            "price": float(price),
            "change_pct": chg_pct,
            "label": label,
        }
    except Exception as exc:  # noqa: BLE001
        logger.debug("market_fetch_failed", exc_info=exc)
    return empty


def fetch_mac_system() -> Dict[str, str]:
    """Best-effort macOS glance stats (battery, CPU load)."""
    out: Dict[str, str] = {"battery": "", "cpu": ""}
    if sys.platform != "darwin":
        return out
    try:
        batt = subprocess.run(
            ["pmset", "-g", "batt"],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        m = re.search(r"(\d+)%", batt.stdout or "")
        if m:
            out["battery"] = f"{m.group(1)}%"
    except Exception:  # noqa: BLE001
        pass
    try:
        load = subprocess.run(
            ["sysctl", "-n", "vm.loadavg"],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        raw = (load.stdout or "").strip().strip("{}")
        parts = raw.split()
        if len(parts) >= 1:
            out["cpu"] = f"Load {parts[0]}"
    except Exception:  # noqa: BLE001
        pass
    return out


async def build_glance_payload() -> Dict[str, Any]:
    now = local_now()
    weather, headlines, market, forecast, system = await asyncio.gather(
        fetch_weather(),
        fetch_bbc_headlines(10),
        fetch_market(),
        fetch_weather_forecast(3),
        asyncio.to_thread(fetch_mac_system),
    )
    return {
        "date": now.strftime("%b %d, %Y"),
        "time": format_time(now).split(" at ", 1)[-1],
        "weekday": now.strftime("%A"),
        "weather": weather,
        "forecast": forecast,
        "headline": headlines[0] if headlines else "",
        "headlines": headlines,
        "market": market.get("label") or "",
        "market_detail": market,
        "battery": system.get("battery", ""),
        "cpu": system.get("cpu", ""),
        "timezone": str(now.tzinfo) if now.tzinfo else "",
    }


async def try_live_info_reply(text: str) -> str | None:
    t = (text or "").strip()
    if not t:
        return None
    if is_action_request(t) or _TASK_RE.search(t):
        return None
    if _TIME_RE.search(t):
        return f"It's {format_time()} on this Mac."
    if _WEATHER_RE.search(t) and not _NEWS_RE.search(t):
        w, forecast = await asyncio.gather(fetch_weather(), fetch_weather_forecast(3))
        lines = [f"Current weather: {w}."]
        for day in forecast[:3]:
            lines.append(f"{day['date']}: {day['summary']}, {day['min']} to {day['max']}.")
        return " ".join(lines)
    if _NEWS_RE.search(t):
        headline = await fetch_bbc_headline()
        if headline:
            return f"Latest BBC World headline: {headline}"
        return "I couldn't fetch BBC headlines right now — try again in a moment."
    return None
