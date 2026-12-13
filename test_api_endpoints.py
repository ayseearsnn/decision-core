from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
import urllib.error
import urllib.request
from typing import Any
from unittest.mock import patch

from api_server import make_handler, serve
from runtime_service import DecisionRuntime


class StubMarketFeed:
    def snapshot(self) -> dict[str, Any]:
        return {
            "status": "live",
            "provider": "test feed",
            "symbols": {},
            "reviews": [],
        }

    def record_review(
        self,
        symbol: str,
        signal_id: str,
        decision: str,
        note: str = "",
    ) -> dict[str, Any]:
        return {
            "symbol": symbol,
            "signal_id": signal_id,
            "decision": decision,
            "note": note,
            "order_placed": False,
        }


def request_json(
    base_url: str,
    path: str,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    timeout: float = 5.0,
) -> tuple[int, dict[str, Any]]:
    """Send an HTTP request and parse the JSON response body."""
    url = f"{base_url.rstrip('/')}{path}"
    data = None
    headers = {"Accept": "application/json"}

    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url=url, data=data, headers=headers, method=method)

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status_code = resp.getcode()
            raw_body = resp.read().decode("utf-8").strip()
            parsed = json.loads(raw_body) if raw_body else {}
            return status_code, parsed
    except urllib.error.HTTPError as exc:
        raw_body = exc.read().decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"HTTP {exc.code} on {method} {path}: {raw_body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(
            f"Could not reach {url} ({exc.reason}). Is api_server.py running?"
        ) from exc


def run_verification(base_url: str) -> None:
    """Verify /health, /step, /status, and /reset in sequence."""
    # 1. /health
    code, health = request_json(base_url, "/health", method="GET")
    assert code == 200, f"Expected 200 from /health, got {code}"
    assert health.get("status") == "ok", f"Unexpected /health payload: {health}"
    print("[PASS] GET /health ->", json.dumps(health))

    # 2. /step (synthetic sample loads)
    step_payload = {
        "loads": {"Matchmaking": 86.0, "Shard_A": 75.0},
        "seed": 42,
    }
    code, step_resp = request_json(base_url, "/step", method="POST", payload=step_payload)
    assert code == 200, f"Expected 200 from /step, got {code}"
    assert "tick" in step_resp, f"Missing 'tick' in /step response: {step_resp}"
    print(
        f"[PASS] POST /step -> tick={step_resp.get('tick')}, "
        f"status={step_resp.get('status')}, "
        f"actions={len(step_resp.get('actions', []))}"
    )

    # 3. /status
    code, status_resp = request_json(base_url, "/status", method="GET")
    assert code == 200, f"Expected 200 from /status, got {code}"
    assert "tick" in status_resp, f"Missing 'tick' in /status response: {status_resp}"
    print(
        f"[PASS] GET /status -> tick={status_resp.get('tick')}, "
        f"cumulative_loss={status_resp.get('cumulative_loss')}, "
        f"last_status={status_resp.get('last_status')}"
    )

    # 4. /reset
    code, reset_resp = request_json(base_url, "/reset", method="POST", payload={})
    assert code == 200, f"Expected 200 from /reset, got {code}"
    print("[PASS] POST /reset ->", json.dumps(reset_resp))


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify api_server.py endpoints using urllib."
    )
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:8080",
        help="Base URL of running api_server.py (default: http://127.0.0.1:8080)",
    )
    args = parser.parse_args()

    try:
        run_verification(args.base_url)
    except (AssertionError, RuntimeError) as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 1

    print("All endpoint checks passed.")
    return 0


class APIEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.state_dir = tempfile.TemporaryDirectory()
        cls.runtime = DecisionRuntime(state_dir=cls.state_dir.name)
        cls.market_feed = StubMarketFeed()
        cls.server = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            make_handler(cls.runtime, market_feed=cls.market_feed),
        )
        cls.server_thread = threading.Thread(
            target=cls.server.serve_forever,
            daemon=True,
        )
        cls.server_thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.server_thread.join()
        cls.state_dir.cleanup()

    def setUp(self) -> None:
        request_json(self.base_url, "/reset", method="POST", payload={})

    def assert_bad_request(self, payload: dict[str, Any]) -> dict[str, Any]:
        request = urllib.request.Request(
            f"{self.base_url}/step",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=5.0)
        self.assertEqual(caught.exception.code, 400)
        try:
            return json.loads(caught.exception.read().decode("utf-8"))
        finally:
            caught.exception.close()

    def test_health_status_step_and_reset(self) -> None:
        code, health = request_json(self.base_url, "/health")
        self.assertEqual(code, 200)
        self.assertEqual(health["status"], "ok")

        code, status = request_json(self.base_url, "/status")
        self.assertEqual(code, 200)
        self.assertEqual(status["tick"], 0)

        code, event = request_json(
            self.base_url,
            "/step",
            method="POST",
            payload={"loads": {"Matchmaking": 86.0}, "seed": 42},
        )
        self.assertEqual(code, 200)
        self.assertEqual(event["tick"], 1)

        code, reset = request_json(
            self.base_url, "/reset", method="POST", payload={}
        )
        self.assertEqual(code, 200)
        self.assertEqual(reset["tick"], 0)

    def test_dashboard_routes_serve_the_ui(self) -> None:
        for path in ("/", "/dashboard"):
            with self.subTest(path=path):
                with urllib.request.urlopen(
                    f"{self.base_url}{path}", timeout=5.0
                ) as response:
                    self.assertEqual(response.status, 200)
                    self.assertIn("text/html", response.headers["Content-Type"])
                    page = response.read().decode("utf-8")
                self.assertIn("<title>Decision Core | Market Terminal</title>", page)
                self.assertIn('id="price-chart"', page)
                self.assertIn('id="signals"', page)
                self.assertIn("BINANCE SPOT", page)
                self.assertIn('id="auth-overlay"', page)

    def test_market_snapshot_and_review_route(self) -> None:
        code, snapshot = request_json(self.base_url, "/market")
        self.assertEqual(code, 200)
        self.assertEqual(snapshot["provider"], "test feed")

        code, review = request_json(
            self.base_url,
            "/market/reviews",
            method="POST",
            payload={
                "symbol": "BTCUSDT",
                "signal_id": "test-signal",
                "decision": "approve",
                "note": "Reviewed",
            },
        )
        self.assertEqual(code, 201)
        self.assertFalse(review["order_placed"])

    def test_api_token_protects_runtime_routes(self) -> None:
        token = "test-token-for-protected-api"
        with tempfile.TemporaryDirectory() as state_dir:
            runtime = DecisionRuntime(state_dir=state_dir)
            server = ThreadingHTTPServer(
                ("127.0.0.1", 0),
                make_handler(runtime, api_token=token, market_feed=StubMarketFeed()),
            )
            server_thread = threading.Thread(
                target=server.serve_forever,
                daemon=True,
            )
            server_thread.start()
            base_url = f"http://127.0.0.1:{server.server_port}"
            try:
                with urllib.request.urlopen(f"{base_url}/", timeout=5.0) as response:
                    self.assertEqual(response.status, 200)

                with self.assertRaises(urllib.error.HTTPError) as caught:
                    urllib.request.urlopen(f"{base_url}/status", timeout=5.0)
                self.assertEqual(caught.exception.code, 401)
                caught.exception.close()

                with self.assertRaises(urllib.error.HTTPError) as caught:
                    urllib.request.urlopen(f"{base_url}/market", timeout=5.0)
                self.assertEqual(caught.exception.code, 401)
                caught.exception.close()

                step_request = urllib.request.Request(
                    f"{base_url}/step",
                    data=b'{"loads":{}}',
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    urllib.request.urlopen(step_request, timeout=5.0)
                self.assertEqual(caught.exception.code, 401)
                caught.exception.close()
                self.assertEqual(runtime.status()["tick"], 0)

                status_request = urllib.request.Request(
                    f"{base_url}/status",
                    headers={"Authorization": f"Bearer {token}"},
                )
                with urllib.request.urlopen(status_request, timeout=5.0) as response:
                    self.assertEqual(response.status, 200)
                    self.assertEqual(json.loads(response.read())["tick"], 0)

                market_request = urllib.request.Request(
                    f"{base_url}/market",
                    headers={"Authorization": f"Bearer {token}"},
                )
                with urllib.request.urlopen(market_request, timeout=5.0) as response:
                    self.assertEqual(json.loads(response.read())["provider"], "test feed")
            finally:
                server.shutdown()
                server.server_close()
                server_thread.join()

    def test_public_bind_requires_a_long_token(self) -> None:
        with patch.dict(os.environ, {"DECISION_CORE_API_TOKEN": ""}):
            with self.assertRaisesRegex(RuntimeError, "without DECISION_CORE_API_TOKEN"):
                serve(host="0.0.0.0", port=0)

    def test_rejects_invalid_step_payload_without_advancing_runtime(self) -> None:
        invalid_payloads = (
            {"loads": []},
            {"loads": {"Unknown": 10}},
            {"loads": {"Matchmaking": "high"}},
            {"loads": {"Matchmaking": float("nan")}},
            {"seed": "42"},
            {"autonomous_enabled": 1},
        )
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                response = self.assert_bad_request(payload)
                self.assertIn("error", response)
                self.assertEqual(self.runtime.status()["tick"], 0)

    def test_rejects_malformed_json(self) -> None:
        request = urllib.request.Request(
            f"{self.base_url}/step",
            data=b'{"loads":',
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=5.0)
        self.assertEqual(caught.exception.code, 400)
        caught.exception.close()


if __name__ == "__main__":
    raise SystemExit(main())