"""Prune gateway client for the OFFLINE Claude calls (synthetic data, smoke test).

Per Prune's docs, Claude goes through Prune with the official Anthropic SDK pointed at
base_url="https://api.withprune.com" and the Prune key (prune_...) as api_key. That is Anthropic's native
Messages API, so nothing is translated (an OpenAI-compatible hop produced an invalid tool_choice).
Prune adds caching, cost tracking, a vaulted Anthropic key and signed receipts.

Gotcha (verified): always send a top-level `system` prompt. Without one, Prune's optimiser inserts a
system-role message at messages[0], which current Claude models reject with a 400.

The live voice path never goes through Prune: Gnani Evon is called directly.
Setup in Prune: Connect -> Providers -> paste your Anthropic key; Connect -> API Keys -> create a key
and put it in PRUNE_API_KEY.
"""
from __future__ import annotations

import anthropic

from ..config import settings


def enabled() -> bool:
    return bool(settings.prune_api_key)


def client() -> anthropic.Anthropic:
    """Anthropic SDK client routed through Prune."""
    base = settings.prune_base_url.rstrip("/")
    if base.endswith("/v1"):  # the SDK appends /v1/messages itself
        base = base[:-3]
    return anthropic.Anthropic(base_url=base, api_key=settings.prune_api_key, timeout=60.0, max_retries=1)
