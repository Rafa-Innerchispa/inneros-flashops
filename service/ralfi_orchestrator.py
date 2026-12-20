"""Ralfi turn: local model + optional bounded MCP tool loop (production + OAuth)."""

from __future__ import annotations

import json
import os
import re
from typing import Any, Callable

from service import mcp_jsonrpc
from service.surface import is_judge

InferFn = Callable[..., dict[str, Any]]

_TOOL_RE = re.compile(
    r"<tool_call>\s*(\{.*?\})\s*</tool_call>",
    re.DOTALL,
)
_TOOL_FENCE_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL | re.IGNORECASE)


def _parse_tool_call(text: str, allowed_names: set[str] | None = None) -> tuple[str, dict[str, Any]] | None:
    match = _TOOL_RE.search(text)
    payload_text = match.group(1) if match else None
    if payload_text is None:
        fence = _TOOL_FENCE_RE.search(text or "")
        if fence:
            payload_text = fence.group(1)
    if payload_text is None:
        stripped = (text or "").strip()
        if stripped.startswith("{") and stripped.endswith("}"):
            payload_text = stripped
        elif allowed_names:
            # Some local models answer with only the tool name when the prompt
            # names it explicitly. Treat that as a zero-argument call only when
            # the name is in the real allowlisted MCP catalog.
            bare = stripped.strip("`").strip()
            if bare in allowed_names:
                return bare, {}
    if payload_text is None:
        return None
    try:
        payload = json.loads(payload_text)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    name = str(payload.get("name") or "").strip()
    if not name:
        return None
    args = payload.get("arguments")
    return name, args if isinstance(args, dict) else {}


def _tool_catalog_hint(tools: list[dict[str, Any]], *, max_tools: int = 24) -> str:
    lines = []
    for tool in tools[:max_tools]:
        name = tool.get("name", "")
        desc = str(tool.get("description") or "")[:160]
        lines.append(f"- {name}: {desc}")
    extra = len(tools) - max_tools
    if extra > 0:
        lines.append(f"- … and {extra} more (use list_mcp_tool_profiles / route_mcp_tools if needed)")
    return "\n".join(lines)


def run_turn(
    *,
    infer: InferFn,
    prompt: str,
    language: str,
    model_id: str,
    history: list[dict[str, str]] | None,
    file_context: str,
    memory_context: str,
    mcp_token: str | None,
    use_mcp: bool,
    persona_context: str = "",
) -> dict[str, Any]:
    if is_judge() or not use_mcp or not mcp_token:
        return infer(
            prompt,
            language,
            context=memory_context,
            model_id=model_id,
            history=history,
            file_context=file_context,
            persona_context=persona_context,
        )

    max_steps = int(os.getenv("FLASHOPS_MCP_MAX_STEPS", "6"))
    tools: list[dict[str, Any]] = []
    tool_log: list[dict[str, Any]] = []
    try:
        mcp_jsonrpc.initialize_session(mcp_token)
        tools = mcp_jsonrpc.list_tools(mcp_token)
    except mcp_jsonrpc.McpError as exc:
        return {
            "text": (
                "No pude conectar con InnerOS MCP en este momento. "
                f"Detalle: {exc.code}. Intenta de nuevo o desactiva herramientas InnerOS."
            ),
            "mcp_error": exc.code,
            "provider_calls_cloud": 0,
        }

    catalog = _tool_catalog_hint(tools)
    system_extra = (
        "\n\nYou may call InnerOS MCP tools when the user needs real data or actions. "
        "To call a tool, respond with ONLY one block:\n"
        '<tool_call>{"name":"TOOL_NAME","arguments":{}}</tool_call>\n'
        "Call one tool at a time. Never repeat the same tool with identical arguments. "
        "After a tool result arrives, either call the next required tool or answer the user "
        "in plain language using the real result.\n"
        "Available tools:\n"
        + catalog
    )
    working_history = list(history or [])
    user_block = prompt
    if memory_context:
        user_block = f"{prompt}\n\n[memory]\n{memory_context[:3000]}"
    if file_context:
        user_block = f"{user_block}\n\n[files]\n{file_context[:12000]}"

    last_result: dict[str, Any] = {}
    seen_calls: set[str] = set()
    repeated_call = False
    allowed_names = {str(tool.get("name") or "") for tool in tools if tool.get("name")}
    for step in range(max_steps):
        augmented_prompt = user_block + system_extra
        if step > 0 and tool_log:
            augmented_prompt = (
                user_block
                + "\n\n[tool_results]\n"
                + json.dumps(tool_log[-3:], ensure_ascii=False)[:8000]
                + "\nThe tool results above are real. Do not repeat an identical tool call. "
                  "If no different tool is needed, answer the user now.\n"
                + system_extra
            )
        last_result = infer(
            augmented_prompt,
            language,
            context="",
            model_id=model_id,
            history=working_history,
            file_context="",
            persona_context=persona_context,
            allow_mcp=True,
        )
        text = str(last_result.get("text") or "")
        parsed = _parse_tool_call(text, allowed_names)
        if not parsed:
            last_result["mcp_tool_calls"] = tool_log
            last_result["mcp_tools_available"] = len(tools)
            return last_result
        name, arguments = parsed
        call_key = json.dumps({"name": name, "arguments": arguments}, sort_keys=True, ensure_ascii=False)
        if call_key in seen_calls:
            repeated_call = True
            break
        seen_calls.add(call_key)
        try:
            out = mcp_jsonrpc.call_tool(mcp_token, name, arguments)
            tool_log.append({"name": name, "arguments": arguments, "result": str(out)[:4000]})
        except mcp_jsonrpc.McpError as exc:
            tool_log.append({"name": name, "arguments": arguments, "error": exc.code})
        working_history.append({"role": "assistant", "content": text})
        working_history.append(
            {
                "role": "user",
                "content": "[tool result] " + json.dumps(tool_log[-1], ensure_ascii=False)[:6000],
            }
        )

    last_ok = next((item for item in reversed(tool_log) if "result" in item), None)
    if last_ok:
        last_result["text"] = (
            "Resultado real de la herramienta `" + str(last_ok.get("name") or "MCP") + "`:\n"
            + str(last_ok.get("result") or "")[:2500]
            + "\n\n(Resumen automático: el modelo local no completó la redacción.)"
        )
    else:
        last_result["text"] = (
            (last_result.get("text") or "")
            + "\n\n(Límite de pasos MCP alcanzado; revisa los resultados parciales.)"
        )
    last_result["mcp_tool_calls"] = tool_log
    last_result["mcp_repeated_call"] = repeated_call
    return last_result
