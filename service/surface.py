"""Deploy surface: judge sandbox vs production Ralfi IA."""

from __future__ import annotations

import os


def surface_mode() -> str:
    raw = os.getenv("FLASHOPS_SURFACE", "judge").strip().lower()
    if raw in {"production", "prod", "ralfi", "real"}:
        return "production"
    return "judge"


def is_judge() -> bool:
    return surface_mode() == "judge"


def is_production() -> bool:
    return surface_mode() == "production"


def capabilities() -> dict[str, bool]:
    prod = is_production()
    return {
        "surface": surface_mode(),
        "oauth_memory": prod,
        "mcp_inneros": prod,
        "nexus_lane": prod,
        "persist_chats": prod,
        "tenant_isolation": prod,
        "anonymous_chat": True,
    }