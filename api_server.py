import argparse
import hmac
import ipaddress
import json
import math
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Tuple

from dashboard import DASHBOARD_HTML
from market_data import BinanceMarketFeed
from runtime_service import DecisionRuntime


MAX_REQUEST_BYTES = 1_048_576


def make_handler(
    runtime: DecisionRuntime,
    api_token: str | None = None,
    market_feed: BinanceMarketFeed | None = None,
):
    class DecisionAPIHandler(BaseHTTPRequestHandler):
        def _send_json(self, status_code: int, payload: Dict[str, Any]) -> None:
            body = json.dumps(payload, indent=2).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def _send_html(self, status_code: int, content: str) -> None:
            body = content.encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(body)

        def _require_auth(self) -> bool:
            if api_token is None:
                return True

            scheme, separator, supplied_token = self.headers.get(
                "Authorization", ""
            ).partition(" ")
            authorized = (
                separator
                and scheme.lower() == "bearer"
                and supplied_token.isascii()
                and hmac.compare_digest(supplied_token, api_token)
            )
            if authorized:
                return True

            self._send_json(401, {"error": "Valid bearer token required"})
            return False

        def _read_json_body(self) -> Tuple[bool, Dict[str, Any]]:
            length_header = self.headers.get("Content-Length", "0")
            try:
                length = int(length_header)
            except ValueError:
                return False, {"error": "Invalid Content-Length header"}

            if length < 0:
                return False, {"error": "Content-Length cannot be negative"}
            if length > MAX_REQUEST_BYTES:
                return False, {"error": "Request body is too large"}
            if length == 0:
                return True, {}

            raw = self.rfile.read(length)
            try:
                data = json.loads(raw.decode("utf-8"))
                if not isinstance(data, dict):
                    return False, {"error": "JSON payload must be an object"}
                return True, data
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                return False, {"error": f"Invalid JSON: {exc}"}

        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]
            if path in ("/", "/dashboard"):
                self._send_html(200, DASHBOARD_HTML)
            elif path == "/health":
                self._send_json(200, {"status": "ok", "service": "autonomous-decision-core"})
            elif path == "/status":
                if self._require_auth():
                    self._send_json(200, runtime.status())
            elif path == "/market":
                if self._require_auth():
                    if market_feed is None:
                        self._send_json(503, {"error": "Market data feed is not configured"})
                    else:
                        self._send_json(200, market_feed.snapshot())
            else:
                self._send_json(404, {"error": "Endpoint not found"})

        def do_POST(self) -> None:
            path = self.path.split("?", 1)[0]
            if path in ("/step", "/reset", "/market/reviews") and not self._require_auth():
                self.close_connection = True
                return

            ok, payload = self._read_json_body()
            if not ok:
                self._send_json(400, payload)
                return

            if path == "/step":
                loads = payload.get("loads", {})
                if not isinstance(loads, dict):
                    self._send_json(400, {"error": "'loads' must be a JSON object"})
                    return

                unknown_nodes = sorted(set(loads) - runtime.topology.keys())
                if unknown_nodes:
                    self._send_json(
                        400,
                        {"error": f"Unknown node(s) in 'loads': {', '.join(unknown_nodes)}"},
                    )
                    return

                validated_loads = {}
                for name, value in loads.items():
                    if isinstance(value, bool) or not isinstance(value, (int, float)):
                        self._send_json(
                            400,
                            {"error": f"Load for {name!r} must be a finite number"},
                        )
                        return
                    try:
                        numeric_value = float(value)
                    except OverflowError:
                        numeric_value = math.inf
                    if not math.isfinite(numeric_value):
                        self._send_json(
                            400,
                            {"error": f"Load for {name!r} must be a finite number"},
                        )
                        return
                    validated_loads[name] = numeric_value

                seed = payload.get("seed", 42)
                if isinstance(seed, bool) or not isinstance(seed, int):
                    self._send_json(400, {"error": "'seed' must be an integer"})
                    return

                autonomous_enabled = payload.get("autonomous_enabled", True)
                if not isinstance(autonomous_enabled, bool):
                    self._send_json(
                        400,
                        {"error": "'autonomous_enabled' must be a boolean"},
                    )
                    return

                event = runtime.process_external_loads(
                    incoming_loads=validated_loads,
                    seed=seed,
                    autonomous_enabled=autonomous_enabled,
                )
                self._send_json(200, event)
            elif path == "/reset":
                self._send_json(200, runtime.reset())
            elif path == "/market/reviews":
                if market_feed is None:
                    self._send_json(503, {"error": "Market data feed is not configured"})
                    return

                symbol = payload.get("symbol")
                signal_id = payload.get("signal_id")
                decision = payload.get("decision")
                note = payload.get("note", "")
                if not isinstance(symbol, str) or not symbol:
                    self._send_json(400, {"error": "'symbol' must be a non-empty string"})
                    return
                if not isinstance(signal_id, str) or not signal_id:
                    self._send_json(400, {"error": "'signal_id' must be a non-empty string"})
                    return
                if decision not in ("approve", "dismiss"):
                    self._send_json(
                        400,
                        {"error": "'decision' must be 'approve' or 'dismiss'"},
                    )
                    return
                if not isinstance(note, str) or len(note) > 500:
                    self._send_json(
                        400,
                        {"error": "'note' must be a string of 500 characters or fewer"},
                    )
                    return
                try:
                    review = market_feed.record_review(
                        symbol=symbol,
                        signal_id=signal_id,
                        decision=decision,
                        note=note,
                    )
                except ValueError as exc:
                    self._send_json(400, {"error": str(exc)})
                    return
                except OSError as exc:
                    self._send_json(500, {"error": f"Could not persist review: {exc}"})
                    return
                self._send_json(201, review)
            else:
                self._send_json(404, {"error": "Endpoint not found"})

        def log_message(self, format: str, *args: Any) -> None:
            # Keep terminal output clean; audit logs are written to decision_audit.jsonl
            return

    return DecisionAPIHandler


def serve(
    host: str = "127.0.0.1",
    port: int = 8080,
    state_dir: str = ".decision_core_state",
) -> None:
    api_token = os.environ.get("DECISION_CORE_API_TOKEN") or None
    if api_token is not None and (len(api_token) < 32 or not api_token.isascii()):
        raise ValueError("DECISION_CORE_API_TOKEN must be at least 32 ASCII characters")

    try:
        is_loopback = ipaddress.ip_address(host).is_loopback
    except ValueError:
        is_loopback = host.lower() == "localhost"
    if not is_loopback and api_token is None:
        raise RuntimeError(
            "Refusing to bind to a public interface without "
            "DECISION_CORE_API_TOKEN (at least 32 characters)."
        )

    runtime = DecisionRuntime(state_dir=state_dir)
    market_feed = BinanceMarketFeed(state_dir=runtime.state_dir)
    handler_cls = make_handler(
        runtime,
        api_token=api_token,
        market_feed=market_feed,
    )
    server = ThreadingHTTPServer((host, port), handler_cls)
    market_feed.start()
    print(f"Decision Core HTTP API listening on http://{host}:{port} (state_dir={state_dir})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Decision Core HTTP API.")
    finally:
        server.server_close()
        market_feed.stop()


def main() -> None:
    parser = argparse.ArgumentParser(description="HTTP/JSON wrapper for DecisionRuntime")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--state-dir", default=".decision_core_state")
    args = parser.parse_args()
    serve(host=args.host, port=args.port, state_dir=args.state_dir)


if __name__ == "__main__":
    main()