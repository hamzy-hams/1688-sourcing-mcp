#!/usr/bin/env python3
"""Stdlib-only JSON-RPC 2.0 stdio MCP server for 1688 Factory Verification & Sourcing."""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, BinaryIO, Callable

ACTOR_SLUG_TILDE = "hamyhams~1688-ai-sourcing-factory-intelligence"
DEFAULT_APIFY_BASE_URL = "https://api.apify.com"
SERVER_NAME = "1688-sourcing-mcp"
SERVER_VERSION = "0.1.0"
SUPPORTED_PROTOCOL_VERSION = "2024-11-05"

_SECRET_PATTERNS = (
    re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]+", re.IGNORECASE),
    re.compile(r"\bapify_api_[A-Za-z0-9._\-]+\b"),
    re.compile(r"([?&]token=)[^&\s\"']+", re.IGNORECASE),
)


class McpToolError(RuntimeError):
    """Sanitized operational error surfaced cleanly in MCP tool result content."""


def redact_secrets(text: str, extra_secrets: tuple[str, ...] = ()) -> str:
    if not text:
        return text
    out = text
    for secret in extra_secrets:
        if secret and len(secret) >= 6:
            out = out.replace(secret, "[REDACTED]")
    out = _SECRET_PATTERNS[0].sub(r"\1[REDACTED]", out)
    out = _SECRET_PATTERNS[1].sub("[REDACTED]", out)
    out = _SECRET_PATTERNS[2].sub(r"\1[REDACTED]", out)
    return out


def get_apify_token() -> str:
    token = os.environ.get("APIFY_TOKEN", "").strip()
    if not token:
        raise McpToolError(
            "Missing APIFY_TOKEN environment variable. Get a free $5/month Apify API token at "
            "https://console.apify.com/settings/integrations and set APIFY_TOKEN in your MCP config."
        )
    return token


def run_actor_sync_items(
    actor_input: dict[str, Any],
    *,
    token: str | None = None,
    base_url: str | None = None,
    timeout_secs: int = 240,
    opener: Callable[..., Any] | None = None,
) -> list[dict[str, Any]]:
    """Invoke Apify run-sync-get-dataset-items and return parsed dataset records without leaking secrets."""
    resolved_token = token if token is not None else get_apify_token()
    api_base = (base_url or os.environ.get("APIFY_API_BASE_URL") or DEFAULT_APIFY_BASE_URL).rstrip("/")
    query = urllib.parse.urlencode({"timeout": int(timeout_secs), "format": "json", "clean": "1"})
    url = f"{api_base}/v2/acts/{ACTOR_SLUG_TILDE}/run-sync-get-dataset-items?{query}"
    payload_bytes = json.dumps(actor_input, ensure_ascii=False).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload_bytes,
        method="POST",
        headers={
            "Authorization": f"Bearer {resolved_token}",
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json",
            "User-Agent": f"{SERVER_NAME}/{SERVER_VERSION}",
        },
    )
    open_fn = opener or urllib.request.urlopen
    try:
        with open_fn(req, timeout=timeout_secs + 15) as resp:
            raw_bytes = resp.read()
    except urllib.error.HTTPError as exc:
        err_body = ""
        try:
            err_body = exc.read().decode("utf-8", errors="replace")[:400]
        except Exception:
            err_body = ""
        safe_body = redact_secrets(err_body, (resolved_token,))
        safe_url = redact_secrets(url, (resolved_token,))
        raise McpToolError(f"Apify API HTTP {exc.code} calling {safe_url}: {safe_body}") from None
    except urllib.error.URLError as exc:
        safe_reason = redact_secrets(str(exc.reason), (resolved_token,))
        raise McpToolError(f"Network error reaching Apify API: {safe_reason}") from None

    if not raw_bytes:
        return []
    try:
        parsed = json.loads(raw_bytes.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise McpToolError(f"Invalid JSON returned by Apify dataset endpoint: {exc}") from None

    if isinstance(parsed, list):
        return [item for item in parsed if isinstance(item, dict)]
    if isinstance(parsed, dict) and isinstance(parsed.get("items"), list):
        return [item for item in parsed["items"] if isinstance(item, dict)]
    raise McpToolError("Unexpected response shape from Apify run-sync-get-dataset-items.")


TOOLS_MANIFEST: list[dict[str, Any]] = [
    {
        "name": "search_verified_1688_factories",
        "description": (
            "Search 1688.com in English or Chinese and return ONLY verified/likely direct manufacturers "
            "(skipping trading middlemen at $0 charge). Strips ¥1 & accessory bait SKUs, converts CNY tiers "
            "to true wholesale USD, estimates air/sea freight, and normalizes B2B English specs."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {
                    "type": "string",
                    "description": "Product keyword in English or Chinese (e.g. 'stainless steel insulated tumbler').",
                },
                "max_items": {
                    "type": "integer",
                    "description": "Maximum verified factory offers to return (1-100, default 10).",
                    "default": 10,
                    "minimum": 1,
                    "maximum": 100,
                },
                "min_factory_score": {
                    "type": "integer",
                    "description": "Minimum 0-100 Factory Integrity Score required (default 60).",
                    "default": 60,
                    "minimum": 0,
                    "maximum": 100,
                },
                "extract_image_specs": {
                    "type": "boolean",
                    "description": "Extract size charts/certs from description images ($0.002 conditional OCR add-on).",
                    "default": False,
                },
            },
            "required": ["keyword"],
        },
    },
    {
        "name": "audit_1688_offer_urls",
        "description": (
            "Audit specific 1688.com offer URLs or numeric offer IDs for factory authenticity (0-100 Integrity Score, "
            "Super/Source Factory badges, SGS/TUV inspections, factory m2), strip ¥1 decoy SKUs, and extract full "
            "B2B English specs + image spec tables."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "offer_urls": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of detail.1688.com / m.1688.com URLs or numeric 1688 offer IDs.",
                    "minItems": 1,
                },
                "extract_image_specs": {
                    "type": "boolean",
                    "description": "Extract embedded technical spec tables from description images (default true).",
                    "default": True,
                },
            },
            "required": ["offer_urls"],
        },
    },
    {
        "name": "scan_1688_wholesale_prices",
        "description": (
            "Fast, low-cost ($0.001/item) wholesale market scan across 1688 search cards. Ideal for rapid "
            "price discovery and deterministic factory vs. trading company screening before deep auditing."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {
                    "type": "string",
                    "description": "Search keyword in English or Chinese.",
                },
                "max_items": {
                    "type": "integer",
                    "description": "Maximum search cards to return (1-200, default 20).",
                    "default": 20,
                    "minimum": 1,
                    "maximum": 200,
                },
            },
            "required": ["keyword"],
        },
    },
]


def build_actor_input_for_tool(name: str, arguments: dict[str, Any] | None) -> dict[str, Any]:
    args = arguments or {}
    default_proxy = {"useApifyProxy": True, "apifyProxyGroups": ["RESIDENTIAL"]}

    if name == "search_verified_1688_factories":
        keyword = str(args.get("keyword") or "").strip()
        if not keyword:
            raise McpToolError("`keyword` must be a non-empty string.")
        max_items = max(1, min(100, int(args.get("max_items", 10))))
        min_score = max(0, min(100, int(args.get("min_factory_score", 60))))
        extract_ocr = bool(args.get("extract_image_specs", False))
        return {
            "keywords": [keyword],
            "maxItems": max_items,
            "includeFullDetails": True,
            "aiNormalizeEnglish": True,
            "extractImageSpecs": extract_ocr,
            "onlyVerifiedManufacturers": True,
            "minIntegrityScore": min_score,
            "proxyConfiguration": default_proxy,
        }

    if name == "audit_1688_offer_urls":
        raw_urls = args.get("offer_urls")
        if isinstance(raw_urls, str):
            urls = [u.strip() for u in raw_urls.split(",") if u.strip()]
        elif isinstance(raw_urls, list):
            urls = [str(u).strip() for u in raw_urls if str(u).strip()]
        else:
            urls = []
        if not urls:
            raise McpToolError("`offer_urls` must contain at least one 1688 URL or offer ID.")
        extract_ocr = bool(args.get("extract_image_specs", True))
        return {
            "offerUrlsOrIds": urls,
            "maxItems": len(urls),
            "includeFullDetails": True,
            "aiNormalizeEnglish": True,
            "extractImageSpecs": extract_ocr,
            "onlyVerifiedManufacturers": False,
            "minIntegrityScore": 0,
            "proxyConfiguration": default_proxy,
        }

    if name == "scan_1688_wholesale_prices":
        keyword = str(args.get("keyword") or "").strip()
        if not keyword:
            raise McpToolError("`keyword` must be a non-empty string.")
        max_items = max(1, min(200, int(args.get("max_items", 20))))
        return {
            "keywords": [keyword],
            "maxItems": max_items,
            "includeFullDetails": False,
            "aiNormalizeEnglish": False,
            "extractImageSpecs": False,
            "onlyVerifiedManufacturers": False,
            "minIntegrityScore": 0,
            "proxyConfiguration": default_proxy,
        }

    raise KeyError(f"Unknown tool: {name}")


def execute_tool_call(
    name: str,
    arguments: dict[str, Any] | None,
    *,
    runner: Callable[[dict[str, Any]], list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """Execute one MCP tool call and return an MCP CallToolResult payload."""
    try:
        actor_input = build_actor_input_for_tool(name, arguments)
    except KeyError as exc:
        raise ValueError(str(exc)) from None
    except (McpToolError, TypeError, ValueError) as exc:
        return {
            "isError": True,
            "content": [{"type": "text", "text": redact_secrets(str(exc))}],
        }

    call_runner = runner or (lambda payload: run_actor_sync_items(payload))
    try:
        items = call_runner(actor_input)
    except McpToolError as exc:
        return {
            "isError": True,
            "content": [{"type": "text", "text": redact_secrets(str(exc))}],
        }
    except Exception as exc:
        return {
            "isError": True,
            "content": [{"type": "text", "text": f"Unexpected tool execution error: {redact_secrets(str(exc))}"}],
        }

    summary = {
        "tool": name,
        "count": len(items),
        "items": items,
    }
    return {
        "isError": False,
        "content": [{"type": "text", "text": json.dumps(summary, indent=2, ensure_ascii=False)}],
    }


def handle_jsonrpc_message(
    msg: dict[str, Any],
    *,
    runner: Callable[[dict[str, Any]], list[dict[str, Any]]] | None = None,
) -> dict[str, Any] | None:
    """Process one JSON-RPC 2.0 request/notification and return response dict (or None for notifications)."""
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
        return {
            "jsonrpc": "2.0",
            "id": msg.get("id") if isinstance(msg, dict) else None,
            "error": {"code": -32600, "message": "Invalid JSON-RPC 2.0 request"},
        }

    method = msg.get("method")
    has_id = "id" in msg
    req_id = msg.get("id")
    params = msg.get("params") if isinstance(msg.get("params"), dict) else {}

    # Notifications (no "id") never produce a response in JSON-RPC 2.0
    if not has_id:
        return None

    if method == "initialize":
        client_ver = str(params.get("protocolVersion") or SUPPORTED_PROTOCOL_VERSION)
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": client_ver,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS_MANIFEST}}

    if method == "resources/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"resources": []}}

    if method == "prompts/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"prompts": []}}

    if method == "tools/call":
        tool_name = str(params.get("name") or "")
        tool_args = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
        try:
            result = execute_tool_call(tool_name, tool_args, runner=runner)
        except ValueError as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": str(exc)},
            }
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def serve_stdio(
    in_stream: BinaryIO | None = None,
    out_stream: BinaryIO | None = None,
    *,
    runner: Callable[[dict[str, Any]], list[dict[str, Any]]] | None = None,
) -> None:
    """Serve newline-delimited JSON-RPC 2.0 messages (with Content-Length framing fallback) over stdio."""
    reader = in_stream or sys.stdin.buffer
    writer = out_stream or sys.stdout.buffer

    while True:
        first_line = reader.readline()
        if not first_line:
            break
        stripped = first_line.strip()
        if not stripped:
            continue

        use_content_length = False
        if not stripped.startswith(b"{") and b":" in stripped:
            headers: dict[bytes, bytes] = {}
            k, v = stripped.split(b":", 1)
            headers[k.strip().lower()] = v.strip()
            while True:
                hdr = reader.readline()
                if not hdr or hdr in (b"\r\n", b"\n"):
                    break
                if b":" in hdr:
                    hk, hv = hdr.split(b":", 1)
                    headers[hk.strip().lower()] = hv.strip()
            if b"content-length" in headers:
                use_content_length = True
                length = int(headers[b"content-length"])
                raw_payload = reader.read(length)
            else:
                raw_payload = stripped
        else:
            raw_payload = stripped

        try:
            parsed = json.loads(raw_payload.decode("utf-8"))
        except json.JSONDecodeError:
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": "Parse error"},
            }
            _write_message(writer, err_resp, content_length=use_content_length)
            continue

        resp = handle_jsonrpc_message(parsed, runner=runner)
        if resp is not None:
            _write_message(writer, resp, content_length=use_content_length)


def _write_message(writer: BinaryIO, payload: dict[str, Any], *, content_length: bool = False) -> None:
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if content_length:
        header = f"Content-Length: {len(encoded)}\r\n\r\n".encode("ascii")
        writer.write(header + encoded)
    else:
        writer.write(encoded + b"\n")
    writer.flush()


def main() -> int:
    serve_stdio()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
