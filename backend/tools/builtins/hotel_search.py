from __future__ import annotations

import os
from typing import Any, Optional

from ..base import Tool, ToolPermission, ToolResult


class HotelSearchTool(Tool):
    name = "hotel_search"
    description = (
        "Search hotels in a city. Tries RollingGo HTTP endpoint if configured; "
        "falls back to built-in web_search. Returns JSON list of hotels."
    )
    permission = ToolPermission.SAFE
    is_read_only = True
    is_concurrency_safe = True
    is_destructive = False
    always_load = False
    should_defer = False

    parameters_schema = {
        "type": "object",
        "properties": {
            "city": {"type": "string"},
            "checkin": {"type": "string"},
            "checkout": {"type": "string"},
            "guests": {"type": "integer"},
        },
        "required": ["city"],
    }

    def __init__(self, registry: "ToolRegistry") -> None:
        self._registry = registry

    async def execute(self, arguments: dict[str, Any]) -> ToolResult:
        city = str(arguments.get("city") or "").strip()
        if not city:
            return ToolResult(ok=False, content="", error="city is required")

        checkin = arguments.get("checkin")
        checkout = arguments.get("checkout")
        guests = int(arguments.get("guests") or 1)

        # Prefer RollingGo HTTP if configured
        api_url = os.environ.get("ROLLINGGO_API_URL")
        api_key = os.environ.get("RollingGo_API_KEY")
        if api_url and api_key:
            try:
                import httpx

                url = api_url.rstrip("/") + "/hotel/search"
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.post(
                        url,
                        json={"city": city, "checkin": checkin, "checkout": checkout, "guests": guests},
                        headers={"Authorization": f"Bearer {api_key}"},
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    return ToolResult(ok=True, content=str(data), raw=data)
            except Exception as exc:  # noqa: BLE001
                # fallthrough to registry web_search
                pass

        # Fallback: ask built-in web_search tool for hotel listings
        try:
            query = f"酒店 {city} {checkin or ''} {checkout or ''}".strip()
            web_search_tool = self._registry.get("web_search")
            if web_search_tool is not None:
                result = await self._registry.execute("web_search", {"query": query, "limit": 8})
                if result.ok:
                    return ToolResult(ok=True, content=result.content, raw={"source": "web_search"})
        except Exception:
            pass

        return ToolResult(ok=False, content="", error="hotel search failed or no backend available")
