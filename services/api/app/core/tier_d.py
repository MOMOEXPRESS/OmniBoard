"""
Tier D — web search and headless browser (Playwright) plus Gmail-in-browser entry.

Local macOS Mail remains Tier B (`mail_*`). Tier D is for the public web and
optional headless Chromium when Playwright is installed on the API host.
"""

from __future__ import annotations

TIER_D_SHIPPED_TOOLS: tuple[str, ...] = (
    "web_search",
    "browser_navigate",
    "browser_search",
    "browser_read_page",
    "gmail_open_web",
)

# Allowed hosts for browser_navigate / browser_read_page (substring match on netloc).
TIER_D_ALLOWED_HOST_SUFFIXES: tuple[str, ...] = (
    "google.com",
    "duckduckgo.com",
    "wikipedia.org",
    "github.com",
    "stackoverflow.com",
    "mail.google.com",
    "gmail.com",
    "outlook.com",
    "office.com",
    "news.ycombinator.com",
)
