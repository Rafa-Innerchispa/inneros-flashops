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
    nexus_enabled = os.getenv("FLASHOPS_NEXUS_ENABLED", "").strip().lower() in {"1", "true", "yes", "on"}
    return {
        "surface": surface_mode(),
        "oauth_memory": prod,
        "oauth_google": prod,
        "mcp_inneros": prod,
        "nexus_lane": nexus_enabled,
        "persist_chats": prod,
        "tenant_isolation": prod,
        "admin_console": prod,
        "login_required": prod,
        "anonymous_chat": not prod,
    }
