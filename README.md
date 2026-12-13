# Autonomous Decision & Simulation Core (`decision-core`)

An installable Python runtime and HTTP/JSON service for load-drift monitoring, probabilistic lookahead risk estimation, and cost-aware intervention (`reroute`, `throttle`, `shed`) across interdependent nodes.

---

## 1. Overview

In high-concurrency distributed systems and live digital economies, localized load spikes propagate across dependent nodes (`spillover`), causing cascading latency or outages. Purely reactive threshold rules often intervene only after saturation has already occurred.

**Autonomous Decision & Simulation Core** continuously tracks node load drift, projects short-horizon risk via Monte Carlo rollouts, and selects constrained actions subject to node capacity, reroute eligibility, and explicit cost weights.

---

## 2. Architecture & Modules

| Module / File | Role | Primary Outputs |
| :--- | :--- | :--- |
| `topology_and_costs.py` | Defines node baselines, capacities, directed spillover graph, reroute targets, SLO/overload weights, and action policies. | Default topology, cost model, and action policy objects. |
| `decision_engine.py` | Computes step drift, runs lookahead risk estimation, and selects/applies constrained `reroute`, `throttle`, or `shed` actions. | Step loss, triggered intervention records, and updated node loads. |
| `benchmark_report.py` | Evaluates multi-trial runs across workloads and policies. | Mean loss, `p95` worst-case loss, and stability rate metrics. |
| `stress_and_export.py` | Runs multi-scenario stress matrices and exports evaluation artifacts. | JSON and CSV reports under `artifacts/`. |
| `runtime_service.py` | Provides the `decision-core` CLI, external load ingestion, persistent state, and audit logging. | `runtime_state.json` and append-only `decision_audit.jsonl`. |
| `market_data.py` | Reads Binance public Spot candles/tickers, calculates rule-based indicators, and records human reviews. | BTCUSDT/ETHUSDT snapshots and append-only `market_reviews.jsonl`. |
| `api_server.py` | Exposes `DecisionRuntime` and the public market feed over a threaded HTTP/JSON interface. | Runtime and market endpoints. |
| `dashboard.py` | Provides the built-in terminal-style market dashboard served by the API. | Live prices, indicators, explanations, and human review controls. |
| `client_config_template.py` | Defines an example client topology and serializable configuration models. | Synthetic example configuration. |
| `client_config_loader.py` | Loads and normalizes client configuration JSON. | Normalized configuration payloads. |

---

## 3. Data Realism & Calibration Note

Current benchmark, stress, and runtime demonstrations use **synthetic load inputs and parametric cost/spillover assumptions** to validate control behavior under load and cascading stress.

Before production rollout, calibrate node capacities, spillover weights, SLO violation penalties, and action costs to the target system's real telemetry and operational constraints.

The market dashboard separately reads public Binance Spot data for BTCUSDT and
ETHUSDT. Its EMA, RSI, return, volume, and volatility summaries are transparent
heuristics, not calibrated forecasts or financial advice. A review approval
only records a human decision; the application does not submit exchange orders.

---

## 4. Installation & Usage

### Install Package (Editable)

```bash
pip install -e .
```

Requires Python 3.10 or later. Installation adds the `decision-core` and
`decision-core-api` commands to the active environment.

### Run the CLI

```bash
decision-core status
decision-core step --loads '{"Matchmaking": 84, "Shard_A": 72}' --seed 42
decision-core status
decision-core reset
```

Use `--state-dir PATH` before the subcommand to select a state and audit
directory. A JSON file can also be supplied with `step --loads-file PATH`.
The runtime writes its state and append-only audit log under
`.decision_core_state/` by default.

### Run the HTTP API

```bash
decision-core-api --host 127.0.0.1 --port 8080
```

Or run it from a source checkout with `python api_server.py`. The service binds
to localhost by default. Once it is running, open
`http://127.0.0.1:8080/` for the market dashboard (also available at
`/dashboard`). The dashboard displays Binance Spot prices and rule-based
analysis for BTCUSDT and ETHUSDT, refreshed every 15 seconds from one-minute
candles.

| Method | Path | Purpose |
| :--- | :--- | :--- |
| `GET` | `/health` | Liveness check. |
| `GET` | `/status` | Current runtime state and average drift scores. |
| `POST` | `/step` | Ingest node loads and return computed actions and losses. |
| `POST` | `/reset` | Reset persisted runtime state to the configured baseline. |
| `GET` | `/market` | Current public market snapshots, indicators, and review history. |
| `POST` | `/market/reviews` | Record an `approve` or `dismiss` review for the current signal. |

The market collector uses Binance's public Spot REST API
([candlestick data](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints)
and [24-hour ticker](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints#24hr-ticker-price-change-statistics)).
No exchange credentials are used. The analysis reports EMA 9/21 alignment,
15/60-minute returns, RSI(14), recent realized volatility, and completed-candle
volume context. Signal strength describes indicator alignment only; it is not
a success probability. Stale or unavailable data is marked and should not be
treated as a current signal.

The review endpoint records a human decision in `market_reviews.jsonl` under
the configured state directory. The approval is not an order authorization:
this demo has no trading integration and never places trades.

Example request:

```bash
curl -X POST http://127.0.0.1:8080/step \
  -H 'Content-Type: application/json' \
  -d '{"loads":{"Matchmaking":86,"Shard_A":75},"seed":42}'
```

`loads` must be an object whose keys are known node names and whose values are
finite numbers. `seed` must be an integer and `autonomous_enabled` (optional)
must be a boolean. Invalid requests receive an HTTP 400 JSON error response.
By default, the API has no authentication and binds only to localhost. Do not
expose it to untrusted networks without a token and transport security. Set
`DECISION_CORE_API_TOKEN` to a random value of at least 32 ASCII characters to
protect `/status`, `/step`, and `/reset`. The dashboard displays a token prompt
when protection is enabled; the token is kept in tab session storage and sent
only in an `Authorization: Bearer` header. Public-interface binds are refused
unless the token is configured.

### Public demo with GitHub Actions

The repository includes a manual `Live demo` workflow. Open the repository on
GitHub, choose **Actions**, select **Live demo**, and run the workflow on
`main`, or [open the Live demo workflow directly](https://github.com/ayseearsnn/decision-core/actions/workflows/live-demo.yml)
to start it. The workflow starts the API and a temporary Cloudflare Quick
Tunnel, prints the public URL and access token in the run summary, and keeps
the demo running for up to about five hours.

Quick Tunnel URLs and action logs are temporary. Treat the generated demo token
as a public demo credential and do not use real application data or credentials.

### Temporary public demo (Quick Tunnel)

For a temporary public URL without a Cloudflare account or custom domain,
install `cloudflared` and run the API with a generated token:

```bash
brew install cloudflared
export DECISION_CORE_API_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
printf 'Dashboard access token: %s\n' "$DECISION_CORE_API_TOKEN"
python3 api_server.py --host 127.0.0.1 --port 8080
```

In a second terminal, start a temporary tunnel:

```bash
cloudflared tunnel --url http://127.0.0.1:8080
```

Open the `https://…trycloudflare.com` URL printed by `cloudflared`, then enter
the access token from the first terminal. Keep both processes running. The
Quick Tunnel URL is temporary and changes when restarted; do not share the
token publicly.

### Verify the API

The unit tests start isolated servers on ephemeral localhost ports and mock
market responses; they require no separately running service or exchange
credentials:

```bash
python -m unittest -v
```

To run the sequential smoke check against an already-running server:

```bash
python test_api_endpoints.py --base-url http://127.0.0.1:8080
```

The smoke check exercises the runtime endpoints and resets runtime state after
a successful run.

### Run benchmarks

```bash
python benchmark_report.py
python stress_and_export.py
```

The benchmark runs policy comparisons over synthetic workloads. The stress
matrix exports JSON and CSV results to `artifacts/`.

## Calibration and deployment

All bundled loads, costs, topology, and spillover values are synthetic
demonstration defaults, not production recommendations. Calibrate them against
the target system's telemetry and operational constraints before deployment.
The client configuration loader currently loads and normalizes configuration
data; the runtime and API continue to use the built-in topology.
