from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import statistics
import threading
from typing import Any, Callable
from urllib.parse import urlencode
from urllib.request import Request, urlopen


BINANCE_API = "https://api.binance.com"
DEFAULT_SYMBOLS = ("BTCUSDT", "ETHUSDT")
DEFAULT_POLL_SECONDS = 15
KLINE_LIMIT = 120
DATA_TIMEOUT_SECONDS = 8
FRESHNESS_LIMIT_SECONDS = 45


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso_utc(value: datetime) -> str:
    return value.isoformat(timespec="seconds")


def _finite_number(value: Any, label: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{label} is not a valid number") from exc
    if not math.isfinite(number):
        raise ValueError(f"{label} is not finite")
    return number


def _ema(values: list[float], period: int) -> float:
    multiplier = 2 / (period + 1)
    average = sum(values[:period]) / period
    for value in values[period:]:
        average = value * multiplier + average * (1 - multiplier)
    return average


def _change_pct(values: list[float], periods: int) -> float | None:
    if len(values) <= periods or values[-periods - 1] == 0:
        return None
    return (values[-1] / values[-periods - 1] - 1) * 100


def _direction(value: float | None) -> int:
    if value is None or value == 0:
        return 0
    return 1 if value > 0 else -1


def analyze_market_data(
    symbol: str,
    klines: list[list[Any]],
    ticker: dict[str, Any],
) -> dict[str, Any]:
    if len(klines) < 62:
        raise ValueError("At least 62 one-minute candles are required")

    closes: list[float] = []
    quote_volumes: list[float] = []
    candle_open_times: list[int] = []
    for index, candle in enumerate(klines):
        if not isinstance(candle, (list, tuple)) or len(candle) < 8:
            raise ValueError(f"Malformed candle at index {index}")
        closes.append(_finite_number(candle[4], "Candle close"))
        quote_volumes.append(_finite_number(candle[7], "Candle quote volume"))
        try:
            candle_open_times.append(int(candle[0]))
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"Malformed candle timestamp at index {index}") from exc
        if closes[-1] <= 0 or quote_volumes[-1] < 0:
            raise ValueError(f"Invalid candle values at index {index}")

    if not isinstance(ticker, dict) or ticker.get("symbol") != symbol:
        raise ValueError("Ticker response does not match the requested symbol")

    price = _finite_number(ticker.get("lastPrice"), "Last price")
    change_24h = _finite_number(ticker.get("priceChangePercent"), "24h change")
    high_24h = _finite_number(ticker.get("highPrice"), "24h high")
    low_24h = _finite_number(ticker.get("lowPrice"), "24h low")
    quote_volume_24h = _finite_number(ticker.get("quoteVolume"), "24h quote volume")
    if price <= 0 or high_24h <= 0 or low_24h <= 0 or quote_volume_24h < 0:
        raise ValueError("Ticker response contains invalid market values")

    completed_closes = closes[:-1]
    close_deltas = [
        current - previous
        for previous, current in zip(completed_closes[:-1], completed_closes[1:])
    ]
    average_gain = sum(max(delta, 0) for delta in close_deltas[:14]) / 14
    average_loss = sum(max(-delta, 0) for delta in close_deltas[:14]) / 14
    for delta in close_deltas[14:]:
        average_gain = (average_gain * 13 + max(delta, 0)) / 14
        average_loss = (average_loss * 13 + max(-delta, 0)) / 14
    if average_loss == 0:
        rsi_14 = 100.0 if average_gain > 0 else 50.0
    else:
        rsi_14 = 100 - 100 / (1 + average_gain / average_loss)

    minute_returns = [
        (current / previous - 1) * 100
        for previous, current in zip(completed_closes[-31:-1], completed_closes[-30:])
    ]
    volatility_30m = (
        statistics.pstdev(minute_returns) * math.sqrt(len(minute_returns))
        if len(minute_returns) > 1
        else 0.0
    )
    completed_volumes = quote_volumes[:-1]
    recent_volume = completed_volumes[-1]
    reference_volumes = completed_volumes[-21:-1]
    average_volume = sum(reference_volumes) / len(reference_volumes)
    volume_ratio = recent_volume / average_volume if average_volume > 0 else None

    ema_fast = _ema(completed_closes, 9)
    ema_slow = _ema(completed_closes, 21)
    ema_spread_pct = (ema_fast / ema_slow - 1) * 100
    change_15m = _change_pct(completed_closes, 15)
    change_60m = _change_pct(completed_closes, 60)
    direction_votes = [
        _direction(ema_spread_pct),
        _direction(change_15m),
        _direction(change_60m),
    ]
    bullish_votes = direction_votes.count(1)
    bearish_votes = direction_votes.count(-1)

    if bullish_votes >= 2 and bullish_votes > bearish_votes:
        bias = "UPWARD_MOMENTUM"
        aligned_votes = bullish_votes
    elif bearish_votes >= 2 and bearish_votes > bullish_votes:
        bias = "DOWNWARD_MOMENTUM"
        aligned_votes = bearish_votes
    else:
        bias = "MIXED"
        aligned_votes = max(bullish_votes, bearish_votes)

    if aligned_votes == 3:
        signal_strength = "STRONG"
    elif aligned_votes == 2:
        signal_strength = "MODERATE"
    else:
        signal_strength = "WEAK"

    risks: list[str] = []
    if volatility_30m >= 0.7:
        risks.append("High 30-minute realized volatility")
    if rsi_14 >= 75:
        risks.append("RSI is in an elevated range")
    elif rsi_14 <= 25:
        risks.append("RSI is in a depressed range")
    if volume_ratio is not None and volume_ratio >= 3:
        risks.append("Recent completed-candle volume is unusually high")

    if risks:
        action = "WAIT_FOR_CONFIRMATION"
    elif bias == "UPWARD_MOMENTUM":
        action = "MONITOR_UPWARD_MOMENTUM"
    elif bias == "DOWNWARD_MOMENTUM":
        action = "MONITOR_DOWNSIDE_RISK"
    else:
        action = "NO_CLEAR_SIGNAL"

    reasons = [
        f"EMA 9/21 spread: {ema_spread_pct:+.3f}%",
        f"15-minute return: {change_15m:+.3f}%" if change_15m is not None else "15-minute return unavailable",
        f"60-minute return: {change_60m:+.3f}%" if change_60m is not None else "60-minute return unavailable",
        f"RSI(14): {rsi_14:.1f}",
    ]
    if volume_ratio is not None:
        reasons.append(f"Completed-candle volume vs 20-candle average: {volume_ratio:.2f}x")
    if risks:
        reasons.extend(risks)

    candle_time = candle_open_times[-2] if len(candle_open_times) > 1 else candle_open_times[-1]
    signal_payload = f"{symbol}:{candle_time}:{bias}:{action}:{ema_spread_pct:.5f}:{rsi_14:.2f}"
    signal_id = hashlib.sha256(signal_payload.encode("utf-8")).hexdigest()[:20]
    fetched_at = _iso_utc(_utc_now())
    history = [
        {
            "time": datetime.fromtimestamp(
                candle_time_ms / 1000, timezone.utc
            ).isoformat(timespec="seconds"),
            "price": close,
        }
        for candle_time_ms, close in zip(candle_open_times[-60:], closes[-60:])
    ]

    return {
        "symbol": symbol,
        "price": price,
        "history": history,
        "change_24h_pct": change_24h,
        "high_24h": high_24h,
        "low_24h": low_24h,
        "quote_volume_24h": quote_volume_24h,
        "change_15m_pct": change_15m,
        "change_60m_pct": change_60m,
        "ema_9": ema_fast,
        "ema_21": ema_slow,
        "ema_spread_pct": ema_spread_pct,
        "rsi_14": rsi_14,
        "volatility_30m_pct": volatility_30m,
        "volume_ratio": volume_ratio,
        "bias": bias,
        "signal_strength": signal_strength,
        "signal_strength_note": "Rule-based indicator alignment; not a calibrated probability.",
        "action": action,
        "reasons": reasons,
        "risks": risks,
        "signal_id": signal_id,
        "candle_open_time": datetime.fromtimestamp(
            candle_time / 1000, timezone.utc
        ).isoformat(timespec="seconds"),
        "fetched_at": fetched_at,
    }


def _fetch_json(url: str) -> Any:
    request = Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "decision-core/0.1 public-market-data",
        },
    )
    with urlopen(request, timeout=DATA_TIMEOUT_SECONDS) as response:
        return json.loads(response.read().decode("utf-8"))


class BinanceMarketFeed:
    def __init__(
        self,
        state_dir: str | Path,
        symbols: tuple[str, ...] = DEFAULT_SYMBOLS,
        poll_interval_seconds: int = DEFAULT_POLL_SECONDS,
        fetch_json: Callable[[str], Any] | None = None,
    ) -> None:
        if not symbols or any(not symbol.isalnum() for symbol in symbols):
            raise ValueError("At least one valid alphanumeric symbol is required")
        if poll_interval_seconds < 5:
            raise ValueError("Market polling interval must be at least 5 seconds")

        self.symbols = tuple(symbol.upper() for symbol in symbols)
        self.poll_interval_seconds = poll_interval_seconds
        self._fetch_json = fetch_json or _fetch_json
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._review_path = Path(state_dir) / "market_reviews.jsonl"
        self._review_path.parent.mkdir(parents=True, exist_ok=True)
        self._reviews = self._load_reviews()
        self._snapshot: dict[str, Any] = {
            "provider": "Binance Spot public market-data API",
            "interval": "1m",
            "poll_interval_seconds": poll_interval_seconds,
            "status": "connecting",
            "updated_at": None,
            "symbols": {
                symbol: {"status": "connecting", "error": None}
                for symbol in self.symbols
            },
            "reviews": self._reviews[-50:],
            "disclaimer": (
                "Informational, rule-based market commentary only. "
                "It is not financial advice and does not place orders."
            ),
        }

    def _load_reviews(self) -> list[dict[str, Any]]:
        if not self._review_path.exists():
            return []
        reviews = []
        for line_number, line in enumerate(
            self._review_path.read_text(encoding="utf-8").splitlines(), start=1
        ):
            if not line.strip():
                continue
            record = json.loads(line)
            if not isinstance(record, dict):
                raise ValueError(f"Invalid market review record at line {line_number}")
            reviews.append(record)
        return reviews[-50:]

    def _fetch_symbol(self, symbol: str) -> dict[str, Any]:
        query = urlencode({"symbol": symbol, "interval": "1m", "limit": KLINE_LIMIT})
        klines = self._fetch_json(f"{BINANCE_API}/api/v3/klines?{query}")
        ticker_query = urlencode({"symbol": symbol})
        ticker = self._fetch_json(
            f"{BINANCE_API}/api/v3/ticker/24hr?{ticker_query}"
        )
        if not isinstance(klines, list):
            raise ValueError(f"Unexpected candle response for {symbol}")
        return analyze_market_data(symbol, klines, ticker)

    def refresh_once(self) -> dict[str, Any]:
        successful = 0
        errors: list[str] = []
        for symbol in self.symbols:
            try:
                data = self._fetch_symbol(symbol)
            except (
                OSError,
                ValueError,
                KeyError,
                TypeError,
                IndexError,
                OverflowError,
            ) as exc:
                message = f"{symbol}: {exc}"
                errors.append(message)
                with self._lock:
                    old_data = self._snapshot["symbols"].get(symbol, {})
                    old_data = dict(old_data)
                    old_data["status"] = (
                        "stale" if "price" in old_data else "unavailable"
                    )
                    old_data["error"] = str(exc)
                    self._snapshot["symbols"][symbol] = old_data
                continue

            data["status"] = "live"
            data["error"] = None
            with self._lock:
                self._snapshot["symbols"][symbol] = data
            successful += 1

        with self._lock:
            if successful == len(self.symbols):
                self._snapshot["status"] = "live"
                self._snapshot["updated_at"] = _iso_utc(_utc_now())
                self._snapshot.pop("errors", None)
            elif successful:
                self._snapshot["status"] = "degraded"
                self._snapshot["updated_at"] = _iso_utc(_utc_now())
                self._snapshot["errors"] = errors
            else:
                previous = self._snapshot["updated_at"]
                self._snapshot["status"] = "stale" if previous else "unavailable"
                self._snapshot["errors"] = errors
        return self.snapshot()

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            result = deepcopy(self._snapshot)
        now = _utc_now()
        for data in result["symbols"].values():
            fetched_at = data.get("fetched_at")
            if not fetched_at:
                data["data_age_seconds"] = None
                continue
            age = max(
                0.0,
                (now - datetime.fromisoformat(fetched_at)).total_seconds(),
            )
            data["data_age_seconds"] = round(age, 1)
            if age > FRESHNESS_LIMIT_SECONDS and data.get("status") == "live":
                data["status"] = "stale"
        return result

    def record_review(
        self,
        symbol: str,
        signal_id: str,
        decision: str,
        note: str = "",
    ) -> dict[str, Any]:
        symbol = symbol.upper()
        if decision not in ("approve", "dismiss"):
            raise ValueError("Decision must be 'approve' or 'dismiss'")
        if len(note) > 500:
            raise ValueError("Review note must be 500 characters or fewer")

        with self._lock:
            current = self._snapshot["symbols"].get(symbol)
            if not current or current.get("signal_id") != signal_id:
                raise ValueError("Signal is unavailable or has changed; refresh before reviewing")
            fetched_at = current.get("fetched_at")
            if (
                current.get("status") != "live"
                or not fetched_at
                or (_utc_now() - datetime.fromisoformat(fetched_at)).total_seconds()
                > FRESHNESS_LIMIT_SECONDS
            ):
                raise ValueError("Signal data is stale; refresh before reviewing")
            record = {
                "symbol": symbol,
                "signal_id": signal_id,
                "action": current["action"],
                "decision": decision,
                "note": note,
                "reviewed_at": _iso_utc(_utc_now()),
                "order_placed": False,
            }
            with self._review_path.open("a", encoding="utf-8") as output:
                output.write(json.dumps(record) + "\n")
            self._reviews.append(record)
            self._snapshot["reviews"] = self._reviews[-50:]
            return record

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._poll_loop,
            name="binance-market-feed",
            daemon=True,
        )
        self._thread.start()

    def _poll_loop(self) -> None:
        while not self._stop_event.is_set():
            self.refresh_once()
            self._stop_event.wait(self.poll_interval_seconds)

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=DATA_TIMEOUT_SECONDS * 2)
