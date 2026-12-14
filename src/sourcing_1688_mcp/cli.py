#!/usr/bin/env python3
"""Zero-dependency one-shot CLI for 1688 Factory Verification & True USD Sourcing."""

from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path
import sys
from typing import Any, Callable, Sequence, TextIO

from sourcing_1688_mcp import __version__
from sourcing_1688_mcp import server


class _CliArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise _CliUsageError(message)


class _CliUsageError(Exception):
    """Raised on invalid CLI arguments to ensure clean stderr messaging with exit code 2."""


def _fmt_usd_range(item: dict[str, Any]) -> str:
    lo = item.get("effective_wholesale_min_usd")
    hi = item.get("effective_wholesale_max_usd")
    if lo is None and hi is None:
        return "N/A"
    if lo is not None and hi is not None:
        lo_f, hi_f = float(lo), float(hi)
        if abs(lo_f - hi_f) < 0.005:
            return f"${lo_f:.2f}"
        return f"${lo_f:.2f}-${hi_f:.2f}"
    val = float(lo if lo is not None else hi)
    return f"${val:.2f}"


def _fmt_freight(item: dict[str, Any]) -> str:
    sea = item.get("estimated_sea_freight_usd_per_unit")
    air = item.get("estimated_air_freight_usd_per_unit")
    if sea is None and air is None:
        return "N/A"
    parts: list[str] = []
    if sea is not None:
        parts.append(f"sea ${float(sea):.2f}")
    if air is not None:
        parts.append(f"air ${float(air):.2f}")
    return " / ".join(parts)


def _extract_row(item: dict[str, Any]) -> dict[str, str]:
    fi = item.get("factory_intelligence") if isinstance(item.get("factory_intelligence"), dict) else {}
    sup_raw = item.get("supplier_raw") if isinstance(item.get("supplier_raw"), dict) else {}

    offer_id = str(item.get("offer_id") or "N/A")
    title = str(item.get("title_en") or item.get("title_zh") or "Untitled").replace("\n", " ").strip()
    score = fi.get("integrity_score")
    classification = str(fi.get("classification") or "unknown")
    score_badge = f"{score}/100 ({classification})" if score is not None else classification

    company = str(fi.get("company_name_en") or sup_raw.get("company_name_zh") or "N/A").replace("\n", " ").strip()
    loc_parts = [p for p in (sup_raw.get("city_zh"), sup_raw.get("province_zh")) if p]
    location = str(fi.get("location_en") or (", ".join(str(p) for p in loc_parts) if loc_parts else "")).strip()
    supplier_loc = f"{company} [{location}]" if location and location not in company else company

    moq_val = item.get("moq")
    moq = str(moq_val) if moq_val is not None else "N/A"
    decoy = "STRIPPED" if item.get("has_decoy_pricing") else "Clean"
    url = str(item.get("url") or (f"https://detail.1688.com/offer/{offer_id}.html" if offer_id != "N/A" else ""))

    sim_val = item.get("similarity_score")
    rank_val = item.get("match_rank")
    visual_tag = ""
    if sim_val is not None:
        visual_tag = f"sim={float(sim_val):.2f}"
    elif rank_val:
        visual_tag = f"#{int(rank_val)}"

    return {
        "offer_id": offer_id,
        "visual": visual_tag,
        "title": title,
        "factory": score_badge,
        "supplier": supplier_loc,
        "usd": _fmt_usd_range(item),
        "moq": moq,
        "decoy": decoy,
        "freight": _fmt_freight(item),
        "url": url,
    }


def _truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: max(1, limit - 1)].rstrip() + "…"


def _escape_md_cell(text: str) -> str:
    return text.replace("|", "\\|")


def format_items(items: list[dict[str, Any]], fmt: str, *, mode: str = "search") -> str:
    if fmt == "json":
        return json.dumps(items, indent=2, ensure_ascii=False)
    if fmt == "jsonl":
        if not items:
            return ""
        return "\n".join(json.dumps(item, ensure_ascii=False) for item in items)

    if not items:
        return (
            f"0 offers matched on 1688 ({mode} mode, $0 charged). "
            "Try lowering --min-score, relaxing --price-min/--price-max/--max-moq, or running `scan` first."
        )

    rows = [_extract_row(item) for item in items]
    has_visual = any(r["visual"] for r in rows)

    if fmt == "md":
        if has_visual:
            lines = [
                f"### 1688 Visual Factory Matches ({len(rows)} offer{'s' if len(rows) != 1 else ''})",
                "",
                "| Offer ID | Match | Title (EN/ZH) | Factory Score | Supplier & Location | True USD | MOQ | Decoy | Freight/u | URL |",
                "|---|---|---|---|---|---|---:|---|---|---|",
            ]
        else:
            lines = [
                f"### 1688 Factory Intelligence ({len(rows)} offer{'s' if len(rows) != 1 else ''})",
                "",
                "| Offer ID | Title (EN/ZH) | Factory Score | Supplier & Location | True USD | MOQ | Decoy | Freight/u | URL |",
                "|---|---|---|---|---|---:|---|---|---|",
            ]
        for r in rows:
            cells = [_escape_md_cell(r["offer_id"])]
            if has_visual:
                cells.append(_escape_md_cell(r["visual"] or "-"))
            cells.extend(
                [
                    _escape_md_cell(_truncate(r["title"], 58)),
                    _escape_md_cell(r["factory"]),
                    _escape_md_cell(_truncate(r["supplier"], 44)),
                    _escape_md_cell(r["usd"]),
                    _escape_md_cell(r["moq"]),
                    _escape_md_cell(r["decoy"]),
                    _escape_md_cell(r["freight"]),
                    _escape_md_cell(r["url"]),
                ]
            )
            lines.append("| " + " | ".join(cells) + " |")
        return "\n".join(lines)

    if fmt == "table":
        cols = [("offer_id", "OFFER_ID", 14)]
        if has_visual:
            cols.append(("visual", "MATCH", 9))
        cols.extend(
            [
                ("factory", "FACTORY_SCORE", 28),
                ("usd", "TRUE_USD", 15),
                ("moq", "MOQ", 6),
                ("decoy", "DECOY", 8),
                ("freight", "FREIGHT/U", 19),
                ("supplier", "SUPPLIER", 36),
                ("title", "TITLE", 44),
                ("url", "URL", 46),
            ]
        )
        prepared: list[dict[str, str]] = []
        widths: dict[str, int] = {key: len(header) for key, header, _ in cols}
        for r in rows:
            pr: dict[str, str] = {}
            for key, _, cap in cols:
                cell = _truncate(r[key], cap) if key != "url" else r[key]
                pr[key] = cell
                widths[key] = max(widths[key], len(cell))
            prepared.append(pr)

        header_line = "  ".join(header.ljust(widths[key]) for key, header, _ in cols).rstrip()
        sep_line = "  ".join("-" * widths[key] for key, _, _ in cols).rstrip()
        out_lines = [header_line, sep_line]
        for pr in prepared:
            out_lines.append("  ".join(pr[key].ljust(widths[key]) for key, _, _ in cols).rstrip())
        return "\n".join(out_lines)

    raise ValueError(f"Unsupported output format: {fmt}")


def _add_output_flags(sub: argparse.ArgumentParser) -> None:
    sub.add_argument(
        "--format",
        choices=("md", "table", "json", "jsonl"),
        default="md",
        help="Output format: token-compact Markdown ('md', default), aligned 'table', 'json', or 'jsonl'.",
    )
    sub.add_argument("--out", metavar="FILE", help="Write formatted output to FILE instead of stdout.")


def _add_buyer_filter_flags(sub: argparse.ArgumentParser) -> None:
    sub.add_argument(
        "--one-per-supplier",
        action="store_true",
        help="Deduplicate to at most 1 best offer per unique factory/supplier ($0 for skipped duplicates).",
    )
    sub.add_argument("--max-moq", type=int, metavar="N", help="Maximum allowed Minimum Order Quantity (pre-billing filter).")
    sub.add_argument("--price-min", type=float, metavar="USD", help="Minimum true wholesale unit price in USD.")
    sub.add_argument("--price-max", type=float, metavar="USD", help="Maximum true wholesale unit price in USD.")
    sub.add_argument("--province", metavar="STR", help="Filter by Chinese province in EN or ZH (e.g. Guangdong, Zhejiang).")
    sub.add_argument("--city", metavar="STR", help="Filter by manufacturing city/cluster in EN or ZH (e.g. Shenzhen, Yongkang).")
    sub.add_argument("--exclude", metavar="KW1,KW2", help="Comma-separated blocked keywords in EN or ZH.")
    sub.add_argument("--max-budget-usd", type=float, metavar="USD", help="Hard PPE budget cap in USD for this run (e.g. 0.05).")


def build_parser() -> argparse.ArgumentParser:
    parser = _CliArgumentParser(
        prog="1688-sourcing",
        description=(
            "Zero-dependency CLI & stdio MCP server for 1688.com factory verification, "
            "decoy SKU filtering, and true USD wholesale sourcing."
        ),
    )
    parser.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command")

    p_search = subparsers.add_parser(
        "search",
        help="Search 1688 in English/Chinese and return verified direct factories ($0.0035/offer; filtered traders = $0).",
    )
    p_search.add_argument("keywords", nargs="+", help="One or more product search keywords in English or Chinese.")
    p_search.add_argument("--max", dest="max_items", type=int, default=10, help="Max offers to deliver (1-100, default: 10).")
    p_search.add_argument("--min-score", type=int, default=60, help="Min 0-100 Factory Integrity Score (default: 60).")
    p_search.add_argument(
        "--all-suppliers",
        action="store_true",
        help="Include trading companies as well (disables default verified-manufacturers-only filter).",
    )
    p_search.add_argument("--ocr", action="store_true", help="Extract spec tables from description images (+$0.002 if found).")
    p_search.add_argument("--no-english", action="store_true", help="Disable AI B2B English normalization.")
    _add_buyer_filter_flags(p_search)
    _add_output_flags(p_search)

    p_audit = subparsers.add_parser(
        "audit",
        help="Audit specific 1688 offer URLs or numeric IDs for factory authenticity, decoy SKUs, and image specs.",
    )
    p_audit.add_argument("urls_or_ids", nargs="+", help="One or more detail.1688.com / m.1688.com URLs or numeric offer IDs.")
    p_audit.add_argument("--no-ocr", action="store_true", help="Disable description image spec OCR extraction.")
    p_audit.add_argument("--no-english", action="store_true", help="Disable AI B2B English normalization.")
    p_audit.add_argument("--max-budget-usd", type=float, metavar="USD", help="Hard PPE budget cap in USD for this run.")
    _add_output_flags(p_audit)

    p_scan = subparsers.add_parser(
        "scan",
        help="Fast low-cost ($0.001/card) wholesale market price & factory screening across 1688 search cards.",
    )
    p_scan.add_argument("keywords", nargs="+", help="One or more product search keywords in English or Chinese.")
    p_scan.add_argument("--max", dest="max_items", type=int, default=20, help="Max search cards to return (1-200, default: 20).")
    p_scan.add_argument("--min-score", type=int, default=0, help="Min 0-100 Factory Integrity Score (default: 0).")
    p_scan.add_argument("--verified-only", action="store_true", help="Return only verified/likely manufacturers ($0 for traders).")
    _add_buyer_filter_flags(p_scan)
    _add_output_flags(p_scan)

    p_image = subparsers.add_parser(
        "image",
        help="Reverse-search 1688 factories by product photo URL, local file (--base64-file), or 1688 offer URL/ID ($0.0035/item flat).",
    )
    p_image.add_argument(
        "targets",
        nargs="*",
        help="Product image URLs (Amazon/Shopify/TikTok) or 1688 offer URLs/IDs (auto-routed).",
    )
    p_image.add_argument(
        "--base64-file",
        action="append",
        default=[],
        metavar="PATH",
        help="Local product photo file to encode as Base64 and search (repeatable).",
    )
    p_image.add_argument(
        "--similar-offer",
        action="append",
        default=[],
        metavar="URL_OR_ID",
        help="Existing 1688 offer URL or numeric ID to find visually similar factories (repeatable).",
    )
    p_image.add_argument(
        "--max-per-image",
        type=int,
        default=10,
        help="Max factory-verified matches per input image (1-100, default: 10).",
    )
    p_image.add_argument(
        "--verified-only",
        action="store_true",
        help="Return only verified/likely manufacturers ($0 for traders; enabled by default unless --all-suppliers).",
    )
    p_image.add_argument(
        "--all-suppliers",
        action="store_true",
        help="Include trading companies as well (disables default verified-manufacturers-only filter).",
    )
    p_image.add_argument(
        "--one-per-supplier",
        action="store_true",
        help="Deduplicate to at most 1 best match per unique factory/supplier ($0 for skipped duplicates).",
    )
    p_image.add_argument(
        "--include-ads",
        action="store_true",
        help="Include 1688 sponsored/P4P ad listings (excluded by default at $0).",
    )
    p_image.add_argument("--min-similarity", type=float, metavar="SCORE", help="Minimum visual similarity score (0.0-2.0).")
    p_image.add_argument("--price-min", type=float, metavar="USD", help="Minimum true wholesale unit price in USD.")
    p_image.add_argument("--price-max", type=float, metavar="USD", help="Maximum true wholesale unit price in USD.")
    p_image.add_argument(
        "--province",
        action="append",
        default=[],
        metavar="STR",
        help="Filter by supplier province or city in EN or ZH (repeatable, e.g. --province Guangdong).",
    )
    p_image.add_argument("--max-budget-usd", type=float, metavar="USD", help="Hard PPE budget cap in USD for this run.")
    _add_output_flags(p_image)

    subparsers.add_parser("mcp", help="Start the JSON-RPC 2.0 stdio MCP server.")
    return parser


def build_actor_payload_from_ns(ns: argparse.Namespace) -> tuple[str, dict[str, Any]]:
    if ns.command == "search":
        tool_args: dict[str, Any] = {
            "keywords": ns.keywords,
            "max_items": ns.max_items,
            "min_factory_score": ns.min_score,
            "only_verified_manufacturers": not ns.all_suppliers,
            "extract_image_specs": ns.ocr,
            "ai_normalize_english": not ns.no_english,
            "one_per_supplier": True if ns.one_per_supplier else None,
            "max_moq": ns.max_moq,
            "price_min_usd": ns.price_min,
            "price_max_usd": ns.price_max,
            "province": ns.province,
            "city": ns.city,
            "exclude_keywords": ns.exclude,
            "max_total_charge_usd": ns.max_budget_usd,
        }
        return "search", server.build_actor_input_for_tool("search_verified_1688_factories", tool_args)

    if ns.command == "audit":
        raw_targets: list[str] = []
        for token in ns.urls_or_ids:
            raw_targets.extend(part.strip() for part in token.split(",") if part.strip())
        tool_args = {
            "offer_urls": raw_targets,
            "extract_image_specs": not ns.no_ocr,
            "ai_normalize_english": not ns.no_english,
            "max_total_charge_usd": ns.max_budget_usd,
        }
        return "audit", server.build_actor_input_for_tool("audit_1688_offer_urls", tool_args)

    if ns.command == "scan":
        tool_args = {
            "keywords": ns.keywords,
            "max_items": ns.max_items,
            "min_factory_score": ns.min_score,
            "only_verified_manufacturers": ns.verified_only,
            "one_per_supplier": True if ns.one_per_supplier else None,
            "max_moq": ns.max_moq,
            "price_min_usd": ns.price_min,
            "price_max_usd": ns.price_max,
            "province": ns.province,
            "city": ns.city,
            "exclude_keywords": ns.exclude,
            "max_total_charge_usd": ns.max_budget_usd,
        }
        return "scan", server.build_actor_input_for_tool("scan_1688_wholesale_prices", tool_args)

    if ns.command == "image":
        image_urls: list[str] = []
        similar_offers: list[str] = list(ns.similar_offer or [])
        for raw_tok in ns.targets or []:
            tok = raw_tok.strip()
            if not tok:
                continue
            low = tok.lower()
            if (tok.isdigit() and 8 <= len(tok) <= 16) or "1688.com/offer/" in low or "offerid=" in low:
                similar_offers.append(tok)
            else:
                image_urls.append(tok)

        images_base64: list[str] = []
        for file_path in ns.base64_file or []:
            p = Path(file_path)
            if not p.is_file():
                raise server.McpToolError(f"Image file not found: {file_path}")
            size = p.stat().st_size
            if size == 0 or size > 15 * 1024 * 1024:
                raise server.McpToolError(f"Image file must be between 1 byte and 15 MB: {file_path}")
            raw_bytes = p.read_bytes()
            is_supported_image = (
                raw_bytes.startswith(b"\xff\xd8\xff")
                or raw_bytes.startswith(b"\x89PNG\r\n\x1a\n")
                or (len(raw_bytes) >= 12 and raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WEBP")
                or raw_bytes.startswith((b"GIF87a", b"GIF89a", b"BM"))
            )
            if not is_supported_image:
                raise server.McpToolError(
                    f"Refusing to upload non-image file via --base64-file (expected JPEG/PNG/WebP/GIF/BMP): {file_path}"
                )
            images_base64.append(base64.b64encode(raw_bytes).decode("ascii"))

        provinces: list[str] = []
        for prov_item in ns.province or []:
            provinces.extend(part.strip() for part in prov_item.split(",") if part.strip())

        tool_args = {
            "image_urls": image_urls,
            "images_base64": images_base64,
            "similar_to_offers": similar_offers,
            "max_results_per_image": ns.max_per_image,
            "only_verified_manufacturers": True if ns.verified_only else (not ns.all_suppliers),
            "one_per_supplier": ns.one_per_supplier,
            "exclude_ads": not ns.include_ads,
            "min_similarity": ns.min_similarity,
            "price_min_usd": ns.price_min,
            "price_max_usd": ns.price_max,
            "provinces": provinces if provinces else None,
            "max_total_charge_usd": ns.max_budget_usd,
        }
        return "image", server.build_actor_input_for_tool("search_1688_by_image", tool_args)

    raise _CliUsageError("Please specify a subcommand: search, audit, scan, image, or mcp.")


def main(
    argv: Sequence[str] | None = None,
    *,
    runner: Callable[[dict[str, Any]], list[dict[str, Any]]] | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    out_stream = stdout or sys.stdout
    err_stream = stderr or sys.stderr
    parser = build_parser()

    try:
        ns = parser.parse_args(list(sys.argv[1:] if argv is None else argv))
    except _CliUsageError as exc:
        print(f"error: {server.redact_secrets(str(exc))}\n", file=err_stream)
        parser.print_usage(err_stream)
        return 2

    if not ns.command:
        parser.print_help(err_stream)
        return 2

    if ns.command == "mcp":
        server.serve_stdio(runner=runner)
        return 0

    try:
        mode, payload = build_actor_payload_from_ns(ns)
    except (server.McpToolError, ValueError, TypeError) as exc:
        print(f"error: {server.redact_secrets(str(exc))}", file=err_stream)
        return 2

    target_slug = server.actor_slug_for_tool("search_1688_by_image") if mode == "image" else server.ACTOR_SLUG_TILDE
    call_runner = runner or (lambda actor_input: server.run_actor_sync_items(actor_input, actor_slug=target_slug))
    try:
        if runner is None:
            server.get_apify_token()
        items = call_runner(payload)
    except server.McpToolError as exc:
        msg = server.redact_secrets(str(exc))
        print(f"error: {msg}", file=err_stream)
        if "Missing APIFY_TOKEN" in msg:
            return 2
        return 1
    except Exception as exc:
        print(f"error: {server.redact_secrets(str(exc))}", file=err_stream)
        return 1

    rendered = format_items(items, ns.format, mode=mode)
    if ns.out:
        out_path = Path(ns.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered + ("\n" if rendered and not rendered.endswith("\n") else ""), encoding="utf-8")
    else:
        if rendered:
            print(rendered, file=out_stream)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
