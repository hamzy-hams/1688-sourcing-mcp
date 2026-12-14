#!/usr/bin/env python3
"""Unit tests for 1688-sourcing-mcp stdio JSON-RPC 2.0 server."""

from __future__ import annotations

import io
import json
import os
from pathlib import Path
import sys
import unittest
from unittest import mock
import urllib.error

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from sourcing_1688_mcp import server  # noqa: E402


class _FakeHttpResponse:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> "_FakeHttpResponse":
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        return False


class TestMcpServerProtocolAndTools(unittest.TestCase):
    def test_initialize_and_tools_list(self) -> None:
        init_resp = server.handle_jsonrpc_message(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {"protocolVersion": "2024-11-05"},
            }
        )
        self.assertIsNotNone(init_resp)
        self.assertEqual(init_resp["result"]["serverInfo"]["name"], "1688-sourcing-mcp")
        self.assertIn("tools", init_resp["result"]["capabilities"])

        # Notifications return None
        notif = server.handle_jsonrpc_message({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self.assertIsNone(notif)

        list_resp = server.handle_jsonrpc_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        tool_names = [t["name"] for t in list_resp["result"]["tools"]]
        self.assertEqual(
            tool_names,
            [
                "search_verified_1688_factories",
                "audit_1688_offer_urls",
                "scan_1688_wholesale_prices",
                "search_1688_by_image",
            ],
        )

    def test_build_actor_inputs_for_all_three_tools(self) -> None:
        p1 = server.build_actor_input_for_tool(
            "search_verified_1688_factories",
            {"keyword": "portable espresso maker", "max_items": 12, "min_factory_score": 70, "extract_image_specs": True},
        )
        self.assertEqual(p1["keywords"], ["portable espresso maker"])
        self.assertEqual(p1["maxItems"], 12)
        self.assertTrue(p1["includeFullDetails"])
        self.assertTrue(p1["onlyVerifiedManufacturers"])
        self.assertEqual(p1["minIntegrityScore"], 70)
        self.assertTrue(p1["extractImageSpecs"])

        p2 = server.build_actor_input_for_tool(
            "audit_1688_offer_urls",
            {"offer_urls": ["https://detail.1688.com/offer/12345.html", "67890"]},
        )
        self.assertEqual(p2["offerUrlsOrIds"], ["https://detail.1688.com/offer/12345.html", "67890"])
        self.assertEqual(p2["maxItems"], 2)
        self.assertTrue(p2["includeFullDetails"])
        self.assertTrue(p2["extractImageSpecs"])
        self.assertFalse(p2["onlyVerifiedManufacturers"])

        p3 = server.build_actor_input_for_tool(
            "scan_1688_wholesale_prices",
            {"keyword": "silicone baby feeding set", "max_items": 25},
        )
        self.assertEqual(p3["keywords"], ["silicone baby feeding set"])
        self.assertEqual(p3["maxItems"], 25)
        self.assertFalse(p3["includeFullDetails"])
        self.assertFalse(p3["aiNormalizeEnglish"])

    def test_run_actor_sync_items_posts_auth_and_redacts_secrets_on_error(self) -> None:
        captured_req = {}

        def fake_opener(req, timeout=0):
            captured_req["url"] = req.full_url
            captured_req["method"] = req.get_method()
            captured_req["auth"] = req.get_header("Authorization")
            captured_req["body"] = json.loads(req.data.decode("utf-8"))
            sample = [{"offer_id": "741928371923", "effective_wholesale_min_usd": 2.48}]
            return _FakeHttpResponse(json.dumps(sample).encode("utf-8"))

        items = server.run_actor_sync_items(
            {"keywords": ["tumbler"], "maxItems": 3},
            token="apify_api_SuperSecretToken999",
            opener=fake_opener,
        )
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["offer_id"], "741928371923")
        self.assertIn("hamyhams~1688-ai-sourcing-factory-intelligence/run-sync-get-dataset-items", captured_req["url"])
        self.assertEqual(captured_req["method"], "POST")
        self.assertEqual(captured_req["auth"], "Bearer apify_api_SuperSecretToken999")

        def failing_opener(req, timeout=0):
            err_fp = io.BytesIO(b'{"error":"invalid token apify_api_SuperSecretToken999"}')
            raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {}, err_fp)

        with self.assertRaises(server.McpToolError) as ctx:
            server.run_actor_sync_items(
                {"keywords": ["tumbler"]},
                token="apify_api_SuperSecretToken999",
                opener=failing_opener,
            )
        self.assertNotIn("apify_api_SuperSecretToken999", str(ctx.exception))
        self.assertIn("[REDACTED]", str(ctx.exception))

    def test_missing_apify_token_returns_clean_tool_error(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=True):
            res = server.handle_jsonrpc_message(
                {
                    "jsonrpc": "2.0",
                    "id": 9,
                    "method": "tools/call",
                    "params": {
                        "name": "scan_1688_wholesale_prices",
                        "arguments": {"keyword": "tumbler"},
                    },
                }
            )
        self.assertTrue(res["result"]["isError"])
        self.assertIn("APIFY_TOKEN", res["result"]["content"][0]["text"])

    def test_stdio_transport_newline_and_content_length(self) -> None:
        fake_items = [{"offer_id": "111", "title_en": "Insulated Tumbler"}]
        req_line = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 42,
                "method": "tools/call",
                "params": {
                    "name": "search_verified_1688_factories",
                    "arguments": {"keyword": "tumbler", "max_items": 5},
                },
            }
        ).encode("utf-8") + b"\n"

        in_buf = io.BytesIO(req_line)
        out_buf = io.BytesIO()
        server.serve_stdio(in_buf, out_buf, runner=lambda payload: fake_items)

        resp = json.loads(out_buf.getvalue().decode("utf-8").strip())
        self.assertEqual(resp["id"], 42)
        self.assertFalse(resp["result"]["isError"])
        body = json.loads(resp["result"]["content"][0]["text"])
        self.assertEqual(body["count"], 1)
        self.assertEqual(body["items"][0]["offer_id"], "111")

        # Also verify Content-Length LSP/MCP framing compatibility
        cl_payload = json.dumps({"jsonrpc": "2.0", "id": 7, "method": "ping"}).encode("utf-8")
        cl_frame = f"Content-Length: {len(cl_payload)}\r\n\r\n".encode("ascii") + cl_payload
        in_cl = io.BytesIO(cl_frame)
        out_cl = io.BytesIO()
        server.serve_stdio(in_cl, out_cl)
        raw_out = out_cl.getvalue()
        self.assertTrue(raw_out.startswith(b"Content-Length:"))
        _, json_part = raw_out.split(b"\r\n\r\n", 1)
        self.assertEqual(json.loads(json_part.decode("utf-8"))["id"], 7)

    def test_v02_filter_arguments_and_cli_delegation(self) -> None:
        payload = server.build_actor_input(
            "search_verified_1688_factories",
            {
                "keyword": "316 stainless steel tumbler",
                "max_items": 8,
                "min_factory_score": 68,
                "one_per_supplier": True,
                "max_moq": 250,
                "price_min_usd": 1.8,
                "price_max_usd": 6.5,
                "province": "Zhejiang",
                "city": "Yongkang",
                "exclude_keywords": ["lid only", "配件"],
                "max_total_charge_usd": 0.05,
            },
        )
        self.assertEqual(payload["keywords"], ["316 stainless steel tumbler"])
        self.assertTrue(payload["onePerSupplier"])
        self.assertEqual(payload["maxMoq"], 250)
        self.assertEqual(payload["priceMin"], 1.8)
        self.assertEqual(payload["priceMax"], 6.5)
        self.assertEqual(payload["province"], "Zhejiang")
        self.assertEqual(payload["city"], "Yongkang")
        self.assertEqual(payload["excludeKeywords"], ["lid only", "配件"])
        self.assertEqual(payload["maxTotalChargeUsd"], 0.05)

        audit_payload = server.build_actor_input(
            "audit_1688_offer_urls",
            {"offer_urls": ["741928371923"], "max_total_charge_usd": 0.02},
        )
        self.assertEqual(audit_payload["maxTotalChargeUsd"], 0.02)

    def test_search_1688_by_image_payload_validation_and_slug_routing(self) -> None:
        p = server.build_actor_input_for_tool(
            "search_1688_by_image",
            {
                "image_urls": ["https://m.media-amazon.com/images/I/sample.jpg"],
                "similar_to_offers": ["944759232751"],
                "max_results_per_image": 8,
                "only_verified_manufacturers": True,
                "one_per_supplier": True,
                "exclude_ads": True,
                "min_similarity": 0.45,
                "price_min_usd": 1.5,
                "price_max_usd": 12.0,
                "provinces": ["Guangdong", "浙江"],
                "max_total_charge_usd": 0.05,
            },
        )
        self.assertEqual(p["imageUrls"], ["https://m.media-amazon.com/images/I/sample.jpg"])
        self.assertEqual(p["similarToOffers"], ["944759232751"])
        self.assertEqual(p["maxResultsPerImage"], 8)
        self.assertTrue(p["onlyVerifiedManufacturers"])
        self.assertTrue(p["onePerSupplier"])
        self.assertTrue(p["excludeAds"])
        self.assertEqual(p["minSimilarity"], 0.45)
        self.assertEqual(p["priceMin"], 1.5)
        self.assertEqual(p["priceMax"], 12.0)
        self.assertEqual(p["provinces"], ["Guangdong", "浙江"])
        self.assertEqual(p["maxTotalChargeUsd"], 0.05)

        with self.assertRaises(server.McpToolError):
            server.build_actor_input_for_tool("search_1688_by_image", {})

        self.assertEqual(
            server.actor_slug_for_tool("search_1688_by_image"),
            "hamyhams~1688-reverse-image-factory-finder",
        )
        self.assertEqual(
            server.actor_slug_for_tool("search_verified_1688_factories"),
            "hamyhams~1688-ai-sourcing-factory-intelligence",
        )

        captured = {}

        def fake_opener(req, timeout=0):
            captured["url"] = req.full_url
            return _FakeHttpResponse(b'[{"offer_id":"812345678901","similarity_score":0.88}]')

        items = server.run_actor_sync_items(
            p,
            actor_slug=server.actor_slug_for_tool("search_1688_by_image"),
            token="apify_api_TestImageToken123",
            opener=fake_opener,
        )
        self.assertIn("hamyhams~1688-reverse-image-factory-finder/run-sync-get-dataset-items", captured["url"])
        self.assertEqual(items[0]["similarity_score"], 0.88)

        with self.assertRaises(server.McpToolError):
            server.build_actor_input(
                "scan_1688_wholesale_prices",
                {"keyword": "tumbler", "price_min_usd": 10.0, "price_max_usd": 5.0},
            )

        with mock.patch("sourcing_1688_mcp.cli.main", return_value=0) as mocked_cli:
            rc = server.main(["--help"])
            self.assertEqual(rc, 0)
            mocked_cli.assert_called_once_with(["--help"])

        with mock.patch("sourcing_1688_mcp.server.serve_stdio") as mocked_stdio:
            rc = server.main([])
            self.assertEqual(rc, 0)
            mocked_stdio.assert_called_once()

    def test_security_base_url_https_and_malformed_content_length(self) -> None:
        with self.assertRaises(server.McpToolError):
            server.run_actor_sync_items(
                {"keywords": ["tumbler"]},
                token="apify_api_Secret123",
                base_url="http://evil.example.com",
            )

        # Malformed and oversized Content-Length must return -32700 without crashing serve_stdio
        bad_stream = (
            b"Content-Length: notanumber\r\n\r\n"
            b"Content-Length: 999999999\r\n\r\n"
        )
        out_buf = io.BytesIO()
        server.serve_stdio(io.BytesIO(bad_stream), out_buf)
        raw = out_buf.getvalue().decode("utf-8")
        self.assertIn("-32700", raw)
        self.assertIn("Invalid Content-Length", raw)


if __name__ == "__main__":
    unittest.main()
