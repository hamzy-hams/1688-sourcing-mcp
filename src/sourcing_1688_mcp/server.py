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
from typing import Any, BinaryIO, Callable, Sequence

from sourcing_1688_mcp import __version__

ACTOR_SLUG_TILDE = "hamyhams~1688-ai-sourcing-factory-intelligence"
IMAGE_ACTOR_SLUG_TILDE = os.environ.get(
    "APIFY_1688_IMAGE_ACTOR_ID",
    "hamyhams~1688-reverse-image-factory-finder",
)
DEFAULT_APIFY_BASE_URL = "https://api.apify.com"
SERVER_NAME = "1688-sourcing-mcp"
SERVER_VERSION = __version__
SUPPORTED_PROTOCOL_VERSION = "2024-11-05"

_SECRET_PATTERNS = (
    re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]+", re.IGNORECASE),
    re.compile(r"\bapify_api_[A-Za-z0-9._\-]+\b"),
    re.compile(r"([?&]token=)[^&\s\"']+", re.IGNORECASE),
)

_CLI_FORWARD_ARGS = frozenset({"-h", "--help", "-V", "--version", "search", "audit", "scan", "image", "mcp"})


class McpToolError(RuntimeError):
    """Sanitized operational error surfaced cleanly in MCP tool result content or CLI stderr."""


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
            "https://console.apify.com/settings/integrations and export APIFY_TOKEN='apify_api_...'."
        )
    return token


def actor_slug_for_tool(name: str) -> str:
    if name == "search_1688_by_image":
        return os.environ.get("APIFY_1688_IMAGE_ACTOR_ID", IMAGE_ACTOR_SLUG_TILDE)
    return ACTOR_SLUG_TILDE


def _validate_apify_base_url(raw_url: str) -> str:
    """Require HTTPS for remote Apify endpoints so APIFY_TOKEN is never sent in cleartext."""
    cleaned = raw_url.strip().rstrip("/")
    parsed = urllib.parse.urlparse(cleaned)
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").lower()
    if scheme == "https" and host:
        return cleaned
    if scheme == "http" and host in ("localhost", "127.0.0.1", "::1"):
        return cleaned
    raise McpToolError(
        "APIFY_API_BASE_URL must use https:// (or http://localhost for local tests)."
    )


def run_actor_sync_items(
    actor_input: dict[str, Any],
    *,
    actor_slug: str | None = None,
    token: str | None = None,
    base_url: str | None = None,
    timeout_secs: int = 240,
    opener: Callable[..., Any] | None = None,
) -> list[dict[str, Any]]:
    """Invoke Apify run-sync-get-dataset-items via Authorization header and return dataset items."""
    resolved_token = token if token is not None else get_apify_token()
    api_base = _validate_apify_base_url(
        base_url or os.environ.get("APIFY_API_BASE_URL") or DEFAULT_APIFY_BASE_URL
    )
    target_slug = (actor_slug or ACTOR_SLUG_TILDE).strip()
    query = urllib.parse.urlencode({"timeout": int(timeout_secs), "format": "json", "clean": "1"})
    url = f"{api_base}/v2/acts/{target_slug}/run-sync-get-dataset-items?{query}"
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
        finally:
            try:
                exc.close()
            except Exception:
                pass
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


_BUYER_FILTER_PROPERTIES: dict[str, Any] = {
    "one_per_supplier": {
        "type": "boolean",
        "description": "Deduplicate to at most 1 best offer per unique factory/supplier ($0 for skipped duplicates).",
        "default": False,
    },
    "max_moq": {
        "type": "integer",
        "description": "Pre-charge filter: maximum Minimum Order Quantity allowed (e.g. 100 or 500).",
        "minimum": 1,
    },
    "price_min_usd": {
        "type": "number",
        "description": "Pre-charge filter: minimum true wholesale unit price in USD (after ¥1 decoy stripping).",
        "minimum": 0,
    },
    "price_max_usd": {
        "type": "number",
        "description": "Pre-charge filter: maximum true wholesale unit price in USD (after ¥1 decoy stripping).",
        "minimum": 0,
    },
    "province": {
        "type": "string",
        "description": "Pre-charge filter: industrial province in English or Chinese (e.g. 'Guangdong', 'Zhejiang').",
    },
    "city": {
        "type": "string",
        "description": "Pre-charge filter: industrial city/cluster in English or Chinese (e.g. 'Shenzhen', 'Yongkang', 'Yiwu').",
    },
    "exclude_keywords": {
        "type": "array",
        "items": {"type": "string"},
        "description": "Pre-charge filter: skip offers matching blocked keywords in English or Chinese (e.g. ['lid only', '配件']).",
    },
    "max_total_charge_usd": {
        "type": "number",
        "description": "Optional hard PPE spend cap in USD for this run (e.g. 0.05 or 0.50).",
        "minimum": 0.001,
    },
}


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
                **_BUYER_FILTER_PROPERTIES,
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
                "max_total_charge_usd": _BUYER_FILTER_PROPERTIES["max_total_charge_usd"],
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
                "only_verified_manufacturers": {
                    "type": "boolean",
                    "description": "When true, filter out trading companies pre-billing ($0).",
                    "default": False,
                },
                "min_factory_score": {
                    "type": "integer",
                    "description": "Minimum 0-100 Factory Integrity Score required (default 0).",
                    "default": 0,
                    "minimum": 0,
                    "maximum": 100,
                },
                **_BUYER_FILTER_PROPERTIES,
            },
            "required": ["keyword"],
        },
    },
    {
        "name": "search_1688_by_image",
        "description": (
            "Reverse-search 1688.com China factories by product photo URL, Base64 image, or existing 1688 offer URL/ID. "
            "Flat $0.0035/item (zero start/base/hidden detail fees); pre-filters sponsored ads, trading middlemen, "
            "and wrong provinces at $0 before billing, strips ¥1 decoy SKUs, and returns B2B English specs + true USD tiers."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "image_urls": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Public HTTP/HTTPS product photo URLs (Amazon, Shopify, TikTok, AliExpress).",
                },
                "images_base64": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Base64-encoded product images or data URIs.",
                },
                "similar_to_offers": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Existing 1688 offer URLs or numeric offer IDs to find visually similar factories.",
                },
                "max_results_per_image": {
                    "type": "integer",
                    "description": "Maximum factory-verified matches per input photo (1-100, default 10).",
                    "default": 10,
                    "minimum": 1,
                    "maximum": 100,
                },
                "only_verified_manufacturers": {
                    "type": "boolean",
                    "description": "Discard trading middlemen before billing ($0 charged; default true).",
                    "default": True,
                },
                "one_per_supplier": {
                    "type": "boolean",
                    "description": "Deduplicate to at most 1 best match per unique factory/supplier ($0 for skipped).",
                    "default": False,
                },
                "exclude_ads": {
                    "type": "boolean",
                    "description": "Drop 1688 sponsored/P4P listings before billing ($0; default true).",
                    "default": True,
                },
                "min_similarity": {
                    "type": "number",
                    "description": "Minimum visual similarity score required (0.0-2.0).",
                    "minimum": 0,
                    "maximum": 2,
                },
                "price_min_usd": {
                    "type": "number",
                    "description": "Minimum true wholesale price in USD (after ¥1 decoy SKU stripping).",
                    "minimum": 0,
                },
                "price_max_usd": {
                    "type": "number",
                    "description": "Maximum true wholesale price in USD (after ¥1 decoy SKU stripping).",
                    "minimum": 0,
                },
                "provinces": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Target supplier provinces/cities in EN or ZH (e.g. ['Guangdong', 'Zhejiang']).",
                },
                "max_total_charge_usd": {
                    "type": "number",
                    "description": "Optional hard PPE spend cap in USD (e.g. 0.05).",
                    "exclusiveMinimum": 0,
                },
            },
        },
    },
]


def _parse_string_list(raw: Any) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        return [part.strip() for part in raw.split(",") if part.strip()]
    if isinstance(raw, (list, tuple)):
        return [str(part).strip() for part in raw if str(part).strip()]
    raise McpToolError("Expected a string or list of strings.")


def _apply_optional_v02_filters(payload: dict[str, Any], args: dict[str, Any], *, budget_only: bool = False) -> None:
    if args.get("max_total_charge_usd") is not None:
        budget = float(args["max_total_charge_usd"])
        if budget <= 0:
            raise McpToolError("`max_total_charge_usd` must be greater than 0.")
        payload["maxTotalChargeUsd"] = budget

    if args.get("cny_to_usd_rate") is not None:
        rate = float(args["cny_to_usd_rate"])
        if rate <= 0:
            raise McpToolError("`cny_to_usd_rate` must be greater than 0.")
        payload["cnyToUsdRate"] = rate

    if budget_only:
        return

    if args.get("one_per_supplier") is not None:
        payload["onePerSupplier"] = bool(args["one_per_supplier"])

    price_min_raw = args.get("price_min_usd", args.get("priceMin"))
    price_max_raw = args.get("price_max_usd", args.get("priceMax"))
    price_min: float | None = None
    price_max: float | None = None
    if price_min_raw is not None:
        price_min = float(price_min_raw)
        if price_min < 0:
            raise McpToolError("`price_min_usd` cannot be negative.")
        payload["priceMin"] = price_min
    if price_max_raw is not None:
        price_max = float(price_max_raw)
        if price_max < 0:
            raise McpToolError("`price_max_usd` cannot be negative.")
        payload["priceMax"] = price_max
    if price_min is not None and price_max is not None and price_min > price_max:
        raise McpToolError("`price_min_usd` cannot be greater than `price_max_usd`.")

    max_moq_raw = args.get("max_moq", args.get("maxMoq"))
    if max_moq_raw is not None:
        max_moq = int(max_moq_raw)
        if max_moq < 1:
            raise McpToolError("`max_moq` must be >= 1.")
        payload["maxMoq"] = max_moq

    province = str(args.get("province") or "").strip()
    if province:
        payload["province"] = province

    city = str(args.get("city") or "").strip()
    if city:
        payload["city"] = city

    exclude_raw = args.get("exclude_keywords", args.get("excludeKeywords"))
    if exclude_raw is not None:
        excluded = _parse_string_list(exclude_raw)
        if excluded:
            payload["excludeKeywords"] = excluded


def build_actor_input_for_tool(name: str, arguments: dict[str, Any] | None) -> dict[str, Any]:
    args = arguments or {}
    default_proxy = {"useApifyProxy": True, "apifyProxyGroups": ["RESIDENTIAL"]}

    if name == "search_verified_1688_factories":
        keywords = _parse_string_list(args.get("keywords")) if args.get("keywords") is not None else []
        if not keywords:
            keyword = str(args.get("keyword") or "").strip()
            if keyword:
                keywords = [keyword]
        if not keywords:
            raise McpToolError("`keyword` must be a non-empty string.")
        max_items = max(1, min(100, int(args.get("max_items", 10))))
        min_score = max(0, min(100, int(args.get("min_factory_score", 60))))
        extract_ocr = bool(args.get("extract_image_specs", False))
        only_verified = bool(args.get("only_verified_manufacturers", True))
        ai_english = bool(args.get("ai_normalize_english", True))
        payload: dict[str, Any] = {
            "keywords": keywords,
            "maxItems": max_items,
            "includeFullDetails": True,
            "aiNormalizeEnglish": ai_english,
            "extractImageSpecs": extract_ocr,
            "onlyVerifiedManufacturers": only_verified,
            "minIntegrityScore": min_score,
            "proxyConfiguration": default_proxy,
        }
        _apply_optional_v02_filters(payload, args)
        return payload

    if name == "audit_1688_offer_urls":
        urls = _parse_string_list(args.get("offer_urls"))
        if not urls:
            raise McpToolError("`offer_urls` must contain at least one 1688 URL or offer ID.")
        extract_ocr = bool(args.get("extract_image_specs", True))
        ai_english = bool(args.get("ai_normalize_english", True))
        payload = {
            "offerUrlsOrIds": urls,
            "maxItems": len(urls),
            "includeFullDetails": True,
            "aiNormalizeEnglish": ai_english,
            "extractImageSpecs": extract_ocr,
            "onlyVerifiedManufacturers": False,
            "minIntegrityScore": 0,
            "proxyConfiguration": default_proxy,
        }
        _apply_optional_v02_filters(payload, args, budget_only=True)
        return payload

    if name == "scan_1688_wholesale_prices":
        keywords = _parse_string_list(args.get("keywords")) if args.get("keywords") is not None else []
        if not keywords:
            keyword = str(args.get("keyword") or "").strip()
            if keyword:
                keywords = [keyword]
        if not keywords:
            raise McpToolError("`keyword` must be a non-empty string.")
        max_items = max(1, min(200, int(args.get("max_items", 20))))
        only_verified = bool(args.get("only_verified_manufacturers", False))
        min_score = max(0, min(100, int(args.get("min_factory_score", 0))))
        payload = {
            "keywords": keywords,
            "maxItems": max_items,
            "includeFullDetails": False,
            "aiNormalizeEnglish": False,
            "extractImageSpecs": False,
            "onlyVerifiedManufacturers": only_verified,
            "minIntegrityScore": min_score,
            "proxyConfiguration": default_proxy,
        }
        _apply_optional_v02_filters(payload, args)
        return payload

    if name == "search_1688_by_image":
        image_urls = _parse_string_list(args.get("image_urls")) if args.get("image_urls") is not None else []
        if args.get("image_url"):
            single = str(args["image_url"]).strip()
            if single and single not in image_urls:
                image_urls.append(single)
        images_base64 = _parse_string_list(args.get("images_base64")) if args.get("images_base64") is not None else []
        similar_offers = (
            _parse_string_list(args.get("similar_to_offers")) if args.get("similar_to_offers") is not None else []
        )
        if not (image_urls or images_base64 or similar_offers):
            raise McpToolError(
                "Provide at least one non-empty `image_urls`, `images_base64`, or `similar_to_offers` value."
            )

        max_per_img = max(1, min(100, int(args.get("max_results_per_image", 10))))
        payload = {
            "maxResultsPerImage": max_per_img,
            "onlyVerifiedManufacturers": bool(args.get("only_verified_manufacturers", True)),
            "onePerSupplier": bool(args.get("one_per_supplier", False)),
            "excludeAds": bool(args.get("exclude_ads", True)),
            "proxyConfiguration": default_proxy,
        }
        if image_urls:
            payload["imageUrls"] = image_urls
        if images_base64:
            payload["imagesBase64"] = images_base64
        if similar_offers:
            payload["similarToOffers"] = similar_offers

        if args.get("min_similarity") is not None:
            sim = float(args["min_similarity"])
            if sim < 0 or sim > 2:
                raise McpToolError("`min_similarity` must be between 0 and 2.")
            payload["minSimilarity"] = sim

        price_min_raw = args.get("price_min_usd", args.get("priceMin"))
        price_max_raw = args.get("price_max_usd", args.get("priceMax"))
        price_min: float | None = None
        price_max: float | None = None
        if price_min_raw is not None:
            price_min = float(price_min_raw)
            if price_min < 0:
                raise McpToolError("`price_min_usd` cannot be negative.")
            payload["priceMin"] = price_min
        if price_max_raw is not None:
            price_max = float(price_max_raw)
            if price_max < 0:
                raise McpToolError("`price_max_usd` cannot be negative.")
            payload["priceMax"] = price_max
        if price_min is not None and price_max is not None and price_min > price_max:
            raise McpToolError("`price_min_usd` cannot be greater than `price_max_usd`.")

        if args.get("provinces") is not None:
            provinces = _parse_string_list(args.get("provinces"))
            if provinces:
                payload["provinces"] = provinces

        if args.get("max_total_charge_usd") is not None:
            budget = float(args["max_total_charge_usd"])
            if budget <= 0:
                raise McpToolError("`max_total_charge_usd` must be greater than 0.")
            payload["maxTotalChargeUsd"] = budget

        return payload

    raise KeyError(f"Unknown tool: {name}")


build_actor_input = build_actor_input_for_tool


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

    target_slug = actor_slug_for_tool(name)
    call_runner = runner or (lambda payload: run_actor_sync_items(payload, actor_slug=target_slug))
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

    # JSON-RPC 2.0 notifications have no "id" and must not emit a response.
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
                try:
                    length = int(headers[b"content-length"])
                except ValueError:
                    length = -1
                if length < 0 or length > 32 * 1024 * 1024:
                    err_resp = {
                        "jsonrpc": "2.0",
                        "id": None,
                        "error": {"code": -32700, "message": "Invalid Content-Length"},
                    }
                    _write_message(writer, err_resp, content_length=True)
                    continue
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


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and (args[0] in _CLI_FORWARD_ARGS or args[0].startswith("-")):
        from sourcing_1688_mcp import cli

        return cli.main(args)
    serve_stdio()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
