#!/usr/bin/env python3
"""Unit tests for v0.2.0 dual-mode CLI, formatters, security redaction, and distribution manifests."""

from __future__ import annotations

import io
import json
import os
from pathlib import Path
import sys
import tempfile
import tomllib
import unittest
from unittest import mock
import urllib.error

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import sourcing_1688_mcp  # noqa: E402
from sourcing_1688_mcp import cli, server  # noqa: E402


SAMPLE_ITEMS = [
    {
        "offer_id": "741928371923",
        "url": "https://detail.1688.com/offer/741928371923.html",
        "title_en": "500ml 304 Stainless Steel Double-Wall Vacuum Insulated Tumbler",
        "title_zh": "304双层不锈钢真空保温杯",
        "effective_wholesale_min_usd": 2.48,
        "effective_wholesale_max_usd": 3.04,
        "has_decoy_pricing": True,
        "decoy_reason": "Stripped ¥1 deposit link",
        "moq": 50,
        "estimated_air_freight_usd_per_unit": 2.1,
        "estimated_sea_freight_usd_per_unit": 0.42,
        "factory_intelligence": {
            "classification": "verified_manufacturer",
            "integrity_score": 92,
            "company_name_en": "Zhejiang Yongkang Vacuum Vessel Co., Ltd.",
            "location_en": "Yongkang, Zhejiang",
        },
        "specs_en": {
            "Inner Liner": "SUS304",
            "Outer Shell": "201 Stainless Steel",
            "Capacity": "500ml",
        },
        "skus": [
            {"sku_id": "1", "name_zh": "定制专拍", "price_cny": 1.0, "is_decoy": True},
            {"sku_id": "2", "name_zh": "500ml磨砂黑", "price_cny": 19.5, "is_decoy": False},
        ],
    }
]


class TestCliCommandsAndFormatters(unittest.TestCase):
    def test_search_subcommand_maps_all_v02_flags_and_formats_md(self) -> None:
        captured: dict = {}

        def fake_runner(payload: dict) -> list[dict]:
            captured.update(payload)
            return SAMPLE_ITEMS

        out = io.StringIO()
        err = io.StringIO()
        rc = cli.main(
            [
                "search",
                "stainless steel tumbler",
                "--max",
                "7",
                "--min-score",
                "68",
                "--ocr",
                "--one-per-supplier",
                "--max-moq",
                "300",
                "--price-min",
                "1.5",
                "--price-max",
                "5.5",
                "--province",
                "Zhejiang",
                "--city",
                "Yongkang",
                "--exclude",
                "lid only, 配件",
                "--max-budget-usd",
                "0.05",
            ],
            runner=fake_runner,
            stdout=out,
            stderr=err,
        )
        self.assertEqual(rc, 0, err.getvalue())
        self.assertEqual(captured["keywords"], ["stainless steel tumbler"])
        self.assertEqual(captured["maxItems"], 7)
        self.assertEqual(captured["minIntegrityScore"], 68)
        self.assertTrue(captured["onlyVerifiedManufacturers"])
        self.assertTrue(captured["includeFullDetails"])
        self.assertTrue(captured["aiNormalizeEnglish"])
        self.assertTrue(captured["extractImageSpecs"])
        self.assertTrue(captured["onePerSupplier"])
        self.assertEqual(captured["maxMoq"], 300)
        self.assertEqual(captured["priceMin"], 1.5)
        self.assertEqual(captured["priceMax"], 5.5)
        self.assertEqual(captured["province"], "Zhejiang")
        self.assertEqual(captured["city"], "Yongkang")
        self.assertEqual(captured["excludeKeywords"], ["lid only", "配件"])
        self.assertEqual(captured["maxTotalChargeUsd"], 0.05)

        rendered = out.getvalue()
        self.assertIn("### 1688 Factory Intelligence (1 offer)", rendered)
        self.assertIn("741928371923", rendered)
        self.assertIn("92/100 (verified_manufacturer)", rendered)
        self.assertIn("$2.48-$3.04", rendered)
        self.assertIn("STRIPPED", rendered)
        self.assertIn("sea $0.42 / air $2.10", rendered)

        # Token compactness check vs pretty JSON
        raw_json = json.dumps(SAMPLE_ITEMS, indent=2, ensure_ascii=False)
        self.assertLess(len(rendered), len(raw_json))

    def test_audit_and_scan_subcommands_and_all_output_formats(self) -> None:
        captured_audit: dict = {}
        out_table = io.StringIO()
        rc = cli.main(
            [
                "audit",
                "https://detail.1688.com/offer/741928371923.html",
                "902567845236",
                "--no-ocr",
                "--max-budget-usd",
                "0.02",
                "--format",
                "table",
            ],
            runner=lambda p: (captured_audit.update(p) or SAMPLE_ITEMS),
            stdout=out_table,
            stderr=io.StringIO(),
        )
        self.assertEqual(rc, 0)
        self.assertEqual(
            captured_audit["offerUrlsOrIds"],
            ["https://detail.1688.com/offer/741928371923.html", "902567845236"],
        )
        self.assertFalse(captured_audit["extractImageSpecs"])
        self.assertEqual(captured_audit["maxTotalChargeUsd"], 0.02)
        self.assertIn("OFFER_ID", out_table.getvalue())
        self.assertIn("741928371923", out_table.getvalue())

        captured_scan: dict = {}
        with tempfile.TemporaryDirectory() as tmpdir:
            out_file = Path(tmpdir) / "scan_results.jsonl"
            rc_scan = cli.main(
                [
                    "scan",
                    "portable espresso maker",
                    "--max",
                    "15",
                    "--verified-only",
                    "--one-per-supplier",
                    "--format",
                    "jsonl",
                    "--out",
                    str(out_file),
                ],
                runner=lambda p: (captured_scan.update(p) or SAMPLE_ITEMS),
                stdout=io.StringIO(),
                stderr=io.StringIO(),
            )
            self.assertEqual(rc_scan, 0)
            self.assertFalse(captured_scan["includeFullDetails"])
            self.assertTrue(captured_scan["onlyVerifiedManufacturers"])
            self.assertTrue(captured_scan["onePerSupplier"])
            written = out_file.read_text(encoding="utf-8").strip()
            self.assertEqual(json.loads(written)["offer_id"], "741928371923")

        out_json = io.StringIO()
        cli.main(["scan", "tumbler", "--format", "json"], runner=lambda p: SAMPLE_ITEMS, stdout=out_json)
        self.assertEqual(json.loads(out_json.getvalue())[0]["offer_id"], "741928371923")

    def test_empty_results_and_zh_fallback_rendering(self) -> None:
        out_empty = io.StringIO()
        rc = cli.main(["search", "nonexistent widget"], runner=lambda p: [], stdout=out_empty)
        self.assertEqual(rc, 0)
        self.assertIn("0 offers matched on 1688", out_empty.getvalue())

        zh_only_item = [
            {
                "offer_id": "88888",
                "title_en": None,
                "title_zh": "硅胶宝宝餐具套装",
                "effective_wholesale_min_usd": 2.64,
                "effective_wholesale_max_usd": 2.64,
                "moq": 20,
                "has_decoy_pricing": False,
                "factory_intelligence": {"classification": "likely_manufacturer", "integrity_score": 64},
                "supplier_raw": {"company_name_zh": "东莞市某硅胶制品有限公司", "city_zh": "东莞", "province_zh": "广东"},
            }
        ]
        rendered = cli.format_items(zh_only_item, "md")
        self.assertIn("硅胶宝宝餐具套装", rendered)
        self.assertIn("东莞市某硅胶制品有限公司", rendered)
        self.assertIn("$2.64", rendered)

    def test_missing_token_exit_code_2_and_http_error_token_redaction(self) -> None:
        err_missing = io.StringIO()
        with mock.patch.dict(os.environ, {}, clear=True):
            rc = cli.main(["search", "tumbler"], stdout=io.StringIO(), stderr=err_missing)
        self.assertEqual(rc, 2)
        self.assertIn("APIFY_TOKEN", err_missing.getvalue())

        err_bad_args = io.StringIO()
        rc_bad = cli.main(["--unknown-flag"], stdout=io.StringIO(), stderr=err_bad_args)
        self.assertEqual(rc_bad, 2)

        secret = "apify_api_TopSecretLiveKey123456"

        def failing_opener(req, timeout=0):
            # Verify token is strictly in Authorization header, never in URL
            self.assertNotIn(secret, req.full_url)
            self.assertNotIn("token=", req.full_url)
            self.assertEqual(req.get_header("Authorization"), f"Bearer {secret}")
            fp = io.BytesIO(f'{{"error":"Rejected token {secret}"}}'.encode("utf-8"))
            raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, fp)

        err_http = io.StringIO()
        with mock.patch.dict(os.environ, {"APIFY_TOKEN": secret}, clear=True):
            with mock.patch("urllib.request.urlopen", side_effect=failing_opener):
                rc_http = cli.main(["scan", "tumbler"], stdout=io.StringIO(), stderr=err_http)
        self.assertEqual(rc_http, 1)
        self.assertNotIn(secret, err_http.getvalue())
        self.assertIn("[REDACTED]", err_http.getvalue())

    def test_image_subcommand_routes_urls_offers_base64_and_formats_similarity(self) -> None:
        captured: dict[str, object] = {}

        def fake_runner(payload: dict) -> list[dict]:
            captured["payload"] = payload
            return [
                {
                    "offer_id": "812345678901",
                    "url": "https://detail.1688.com/offer/812345678901.html",
                    "title_en": "304 Insulated Tumbler",
                    "similarity_score": 0.87,
                    "match_rank": 1,
                    "effective_wholesale_min_usd": 2.45,
                    "effective_wholesale_max_usd": 3.10,
                    "moq": 50,
                    "has_decoy_pricing": True,
                    "factory_intelligence": {
                        "classification": "verified_manufacturer",
                        "integrity_score": 88,
                        "company_name_en": "Yongkang Cup Factory",
                        "location_en": "Jinhua, Zhejiang",
                    },
                }
            ]

        with tempfile.TemporaryDirectory() as tmpdir:
            img_file = Path(tmpdir) / "photo.jpg"
            img_file.write_bytes(b"\xff\xd8\xff\xe0TESTJPEG")

            out_buf = io.StringIO()
            err_buf = io.StringIO()
            rc = cli.main(
                [
                    "image",
                    "https://m.media-amazon.com/images/I/sample.jpg",
                    "https://detail.1688.com/offer/944759232751.html",
                    "--base64-file",
                    str(img_file),
                    "--max-per-image",
                    "6",
                    "--one-per-supplier",
                    "--min-similarity",
                    "0.5",
                    "--price-min",
                    "1.5",
                    "--price-max",
                    "8.0",
                    "--province",
                    "Guangdong",
                    "--province",
                    "浙江",
                    "--max-budget-usd",
                    "0.05",
                    "--format",
                    "md",
                ],
                runner=fake_runner,
                stdout=out_buf,
                stderr=err_buf,
            )

        self.assertEqual(rc, 0, msg=err_buf.getvalue())
        payload = captured["payload"]
        self.assertEqual(payload["imageUrls"], ["https://m.media-amazon.com/images/I/sample.jpg"])
        self.assertEqual(payload["similarToOffers"], ["https://detail.1688.com/offer/944759232751.html"])
        self.assertEqual(len(payload["imagesBase64"]), 1)
        self.assertEqual(payload["maxResultsPerImage"], 6)
        self.assertTrue(payload["onlyVerifiedManufacturers"])
        self.assertTrue(payload["onePerSupplier"])
        self.assertTrue(payload["excludeAds"])
        self.assertEqual(payload["minSimilarity"], 0.5)
        self.assertEqual(payload["provinces"], ["Guangdong", "浙江"])
        self.assertEqual(payload["maxTotalChargeUsd"], 0.05)

        md_out = out_buf.getvalue()
        self.assertIn("1688 Visual Factory Matches", md_out)
        self.assertIn("sim=0.87", md_out)
        self.assertIn("88/100 (verified_manufacturer)", md_out)

    def test_image_base64_file_rejects_non_image_secret_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            secret_file = Path(tmpdir) / ".env"
            secret_file.write_text("APIFY_TOKEN=apify_api_supersecret123456\n", encoding="utf-8")

            err_buf = io.StringIO()
            rc = cli.main(
                ["image", "--base64-file", str(secret_file)],
                runner=lambda p: [],
                stdout=io.StringIO(),
                stderr=err_buf,
            )
        self.assertEqual(rc, 2)
        self.assertIn("Refusing to upload non-image file", err_buf.getvalue())
        self.assertNotIn("apify_api_supersecret123456", err_buf.getvalue())


class TestDistributionAssetsAndVersionParity(unittest.TestCase):
    def test_version_parity_and_zero_dependencies(self) -> None:
        self.assertEqual(sourcing_1688_mcp.__version__, "0.3.0")
        self.assertEqual(server.SERVER_VERSION, "0.3.0")

        pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertEqual(pyproject["project"]["name"], "1688-sourcing-mcp")
        self.assertEqual(pyproject["project"]["version"], "0.3.0")
        self.assertEqual(pyproject["project"]["dependencies"], [])
        scripts = pyproject["project"]["scripts"]
        self.assertEqual(scripts["1688-sourcing"], "sourcing_1688_mcp.cli:main")
        self.assertEqual(scripts["1688-sourcing-mcp"], "sourcing_1688_mcp.server:main")

    def test_server_json_mcp_registry_constraints(self) -> None:
        data = json.loads((REPO_ROOT / "server.json").read_text(encoding="utf-8"))
        self.assertEqual(data["version"], "0.3.0")
        self.assertEqual(data["name"], "io.github.hamzy-hams/1688-sourcing-mcp")
        self.assertLessEqual(len(data["description"]), 100)
        self.assertGreater(len(data["description"]), 20)
        self.assertEqual(data["icons"][0]["sizes"], ["512x512"])
        self.assertTrue(data["remotes"][0]["url"].startswith("https://mcp.apify.com/"))
        self.assertIn("hamyhams/1688-reverse-image-factory-finder", data["remotes"][0]["url"])

    def test_openapi_31_schema_validity(self) -> None:
        spec = json.loads((REPO_ROOT / "openapi.json").read_text(encoding="utf-8"))
        self.assertEqual(spec["openapi"], "3.1.0")
        self.assertEqual(spec["info"]["version"], "0.3.0")
        self.assertEqual(spec["components"]["securitySchemes"]["bearerAuth"]["scheme"], "bearer")

        endpoint = "/v2/acts/hamyhams~1688-ai-sourcing-factory-intelligence/run-sync-get-dataset-items"
        self.assertIn(endpoint, spec["paths"])
        post_op = spec["paths"][endpoint]["post"]
        self.assertEqual(post_op["operationId"], "run1688FactoryIntelligence")

        img_endpoint = "/v2/acts/hamyhams~1688-reverse-image-factory-finder/run-sync-get-dataset-items"
        self.assertIn(img_endpoint, spec["paths"])
        self.assertEqual(spec["paths"][img_endpoint]["post"]["operationId"], "run1688ReverseImageFactoryFinder")
        self.assertIn("ImageActorInput", spec["components"]["schemas"])

        props = spec["components"]["schemas"]["ActorInput"]["properties"]
        for expected_field in (
            "keywords",
            "offerUrlsOrIds",
            "maxItems",
            "includeFullDetails",
            "aiNormalizeEnglish",
            "extractImageSpecs",
            "onlyVerifiedManufacturers",
            "minIntegrityScore",
            "onePerSupplier",
            "priceMin",
            "priceMax",
            "maxMoq",
            "province",
            "city",
            "excludeKeywords",
            "maxTotalChargeUsd",
            "cnyToUsdRate",
        ):
            self.assertIn(expected_field, props)

    def test_claude_marketplace_glama_skill_and_llms_txt(self) -> None:
        mp = json.loads((REPO_ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(mp["metadata"]["version"], "0.3.0")
        self.assertNotIn("homepage", mp["metadata"])
        plugins_by_name = {p["name"]: p for p in mp["plugins"]}
        self.assertIn("1688-sourcing-skill", plugins_by_name)
        self.assertIn("1688-sourcing-mcp", plugins_by_name)
        skill_rel = plugins_by_name["1688-sourcing-skill"]["skills"][0].lstrip("./")
        skill_path = REPO_ROOT / skill_rel / "SKILL.md"
        self.assertTrue(skill_path.is_file())

        skill_text = skill_path.read_text(encoding="utf-8")
        self.assertTrue(skill_text.startswith("---\n"))
        _, fm_block, body = skill_text.split("---\n", 2)
        fm_lines = {
            line.split(":", 1)[0].strip(): line.split(":", 1)[1].strip()
            for line in fm_block.strip().splitlines()
            if ":" in line
        }
        self.assertEqual(fm_lines.get("name"), "1688-sourcing")
        self.assertTrue(10 <= len(fm_lines.get("description", "").split()) <= 45)
        self.assertIn("uvx --from 1688-sourcing-mcp 1688-sourcing", body)
        self.assertIn("Authorization: Bearer $APIFY_TOKEN", body)
        self.assertIn("--max-budget-usd", body)

        glama = json.loads((REPO_ROOT / "glama.json").read_text(encoding="utf-8"))
        self.assertEqual(glama["$schema"], "https://glama.ai/mcp/schemas/server.json")
        self.assertIn("hamzy-hams", glama["maintainers"])

        llms = (REPO_ROOT / "llms.txt").read_text(encoding="utf-8")
        for tool in server.TOOLS_MANIFEST:
            self.assertIn(tool["name"], llms)
        self.assertIn("npx skills add hamzy-hams/1688-sourcing-mcp", llms)
        self.assertIn("openapi.json", llms)

    def test_n8n_workflows_valid_and_use_zero_custom_nodes(self) -> None:
        wf_dir = REPO_ROOT / "workflows"
        expected = {
            "n8n-amazon-photo-to-1688-factory-sheet.json": [
                "hamyhams~1688-reverse-image-factory-finder",
                "hamyhams~1688-ai-sourcing-factory-intelligence",
            ],
            "n8n-weekly-1688-supplier-price-moq-monitor.json": [
                "hamyhams~1688-ai-sourcing-factory-intelligence",
            ],
        }
        for filename, expected_actors in expected.items():
            path = wf_dir / filename
            self.assertTrue(path.is_file(), filename)
            wf = json.loads(path.read_text(encoding="utf-8"))
            self.assertTrue(wf.get("name"))
            nodes = wf.get("nodes") or []
            node_names = {n["name"] for n in nodes}
            self.assertEqual(len(node_names), len(nodes), filename)
            self.assertGreaterEqual(len(node_names), 4)
            for n in nodes:
                self.assertTrue(n["type"].startswith("n8n-nodes-base."), n["type"])
            stickies = [n for n in nodes if n["type"] == "n8n-nodes-base.stickyNote"]
            for i, a in enumerate(stickies):
                ax1, ay1 = a["position"]
                ax2, ay2 = ax1 + a["parameters"]["width"], ay1 + a["parameters"]["height"]
                for b in stickies[i + 1 :]:
                    bx1, by1 = b["position"]
                    bx2, by2 = bx1 + b["parameters"]["width"], by1 + b["parameters"]["height"]
                    self.assertTrue(
                        ax2 <= bx1 or bx2 <= ax1 or ay2 <= by1 or by2 <= ay1,
                        f"Sticky overlap in {filename}: {a['name']} vs {b['name']}",
                    )
            raw = json.dumps(wf)
            for expected_actor in expected_actors:
                self.assertIn(expected_actor, raw)
            self.assertNotIn("apify_api_", raw.replace("apify_api_YOUR_TOKEN", ""))
            for src, targets in (wf.get("connections") or {}).items():
                self.assertIn(src, node_names)
                for branch in targets.get("main") or []:
                    for edge in branch:
                        self.assertIn(edge["node"], node_names)

    def test_hermes_portable_plugin_manifest_and_skill(self) -> None:
        plugin_root = REPO_ROOT / "hermes-plugin"
        manifest = json.loads((plugin_root / "plugin.json").read_text(encoding="utf-8"))
        mcp_cfg = json.loads((plugin_root / "mcp.json").read_text(encoding="utf-8"))

        self.assertEqual(manifest["$schema"], "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json")
        self.assertEqual(manifest["name"], "1688-sourcing")
        self.assertEqual(manifest["version"], sourcing_1688_mcp.__version__)
        self.assertEqual(mcp_cfg["$schema"], "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json")

        servers = mcp_cfg["mcpServers"]
        self.assertEqual(list(servers.keys()), ["1688-sourcing-apify"])
        self.assertEqual(servers["1688-sourcing-apify"]["type"], "streamable-http")
        self.assertTrue(servers["1688-sourcing-apify"]["url"].startswith("https://mcp.apify.com/?tools="))

        hermes_servers = manifest["extensions"]["com.nousresearch.hermes"]["servers"]
        self.assertEqual(set(hermes_servers.keys()), set(servers.keys()))
        apify_policy = hermes_servers["1688-sourcing-apify"]
        self.assertEqual(apify_policy["trust"], "untrusted")
        self.assertEqual(apify_policy["spend_limit"], 5)
        self.assertEqual(apify_policy["cost_unit"], "USD")
        for tool_name in (
            "hamyhams--1688-ai-sourcing-factory-intelligence",
            "hamyhams--1688-reverse-image-factory-finder",
        ):
            self.assertIn(tool_name, apify_policy["costs"])

        disallowed_suffixes = {".py", ".js", ".mjs", ".cjs", ".ts", ".sh", ".bash"}
        for path in plugin_root.rglob("*"):
            self.assertFalse(path.is_symlink(), f"Symlink not allowed: {path}")
            if path.is_file():
                self.assertNotIn(path.suffix.lower(), disallowed_suffixes, f"Code file not allowed: {path}")

        skill_path = plugin_root / "skills" / "1688-factory-sourcing" / "SKILL.md"
        self.assertTrue(skill_path.is_file())
        skill_text = skill_path.read_text(encoding="utf-8")
        self.assertTrue(skill_text.startswith("---\n"))
        _, fm_block, _ = skill_text.split("---\n", 2)
        fm_lines = {
            line.split(":", 1)[0].strip(): line.split(":", 1)[1].strip()
            for line in fm_block.strip().splitlines()
            if ":" in line
        }
        self.assertEqual(fm_lines.get("name"), "1688-factory-sourcing")
        self.assertTrue(0 < len(fm_lines.get("description", "")) < 1024)
        self.assertTrue((plugin_root / "README.md").is_file())
        self.assertTrue((plugin_root / "LICENSE").is_file())


if __name__ == "__main__":
    unittest.main()
