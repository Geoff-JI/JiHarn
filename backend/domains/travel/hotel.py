from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

import httpx


def _rollinggo_search(url: str, api_key: str, payload: Dict[str, Any]) -> Optional[dict]:
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    try:
        with httpx.Client(timeout=10.0) as client:
            r = client.post(url, json=payload, headers=headers)
            r.raise_for_status()
            return r.json()
    except Exception:
        return None


def search_hotels(
    *,
    city: str,
    checkin: Optional[str] = None,
    checkout: Optional[str] = None,
    guests: Optional[int] = 1,
    extras: Optional[dict] = None,
) -> List[dict]:
    """Search hotels using RollingGo HTTP endpoint if available, else return
    lightweight web-search like fallback results.

    Returns a list of result dicts with keys: title, price (optional), address, url.
    """
    api_url = os.environ.get("ROLLINGGO_API_URL")
    api_key = os.environ.get("RollingGo_API_KEY")
    payload = {
        "city": city,
        "checkin": checkin,
        "checkout": checkout,
        "guests": guests,
    }
    if extras:
        payload.update(extras)

    if api_url and api_key:
        resp = _rollinggo_search(api_url.rstrip("/") + "/hotel/search", api_key, payload)
        if isinstance(resp, dict) and resp.get("results"):
            return resp.get("results")

    # Fallback: lightweight aggregation using simple search hints
    query = f"酒店 {city} {checkin or ''} {checkout or ''}".strip()
    # Return minimal placeholder results for now; actual enrichment happens via tools.
    return [{"title": f"Search results for: {query}", "address": "", "url": "", "price": ""}]
