import tempfile
import unittest
from urllib.parse import parse_qs, urlparse

from market_data import BinanceMarketFeed, analyze_market_data


def make_klines(count: int = 80) -> list[list[object]]:
    candles = []
    start = 1_700_000_000_000
    for index in range(count):
        close = 100 + index * 0.2
        candles.append(
            [
                start + index * 60_000,
                str(close),
                str(close + 0.1),
                str(close - 0.1),
                str(close),
                "10",
                start + (index + 1) * 60_000 - 1,
                "100",
                100,
                "5",
                "50",
                "0",
            ]
        )
    return candles


def make_ticker(symbol: str) -> dict[str, str]:
    return {
        "symbol": symbol,
        "lastPrice": "116.0",
        "priceChangePercent": "2.5",
        "highPrice": "118.0",
        "lowPrice": "110.0",
        "quoteVolume": "123456",
    }


class MarketAnalysisTests(unittest.TestCase):
    def test_analysis_explains_rule_based_direction_and_risk(self) -> None:
        analysis = analyze_market_data(
            "BTCUSDT",
            make_klines(),
            make_ticker("BTCUSDT"),
        )

        self.assertEqual(analysis["bias"], "UPWARD_MOMENTUM")
        self.assertEqual(analysis["signal_strength"], "STRONG")
        self.assertEqual(analysis["action"], "WAIT_FOR_CONFIRMATION")
        self.assertIn("RSI is in an elevated range", analysis["risks"])
        self.assertIn("not a calibrated probability", analysis["signal_strength_note"])
        self.assertEqual(len(analysis["history"]), 60)

    def test_analysis_rejects_insufficient_or_mismatched_market_data(self) -> None:
        with self.assertRaisesRegex(ValueError, "At least 62"):
            analyze_market_data("BTCUSDT", make_klines(20), make_ticker("BTCUSDT"))

        with self.assertRaisesRegex(ValueError, "does not match"):
            analyze_market_data("BTCUSDT", make_klines(), make_ticker("ETHUSDT"))

    def test_flat_market_is_mixed_instead_of_falsely_bearish(self) -> None:
        candles = make_klines()
        for candle in candles:
            candle[4] = "100"

        analysis = analyze_market_data(
            "BTCUSDT",
            candles,
            make_ticker("BTCUSDT"),
        )
        self.assertEqual(analysis["bias"], "MIXED")
        self.assertEqual(analysis["signal_strength"], "WEAK")

    def test_partial_candle_updates_price_without_churning_signal_id(self) -> None:
        candles = make_klines()
        first = analyze_market_data("BTCUSDT", candles, make_ticker("BTCUSDT"))
        candles[-1][4] = "200"
        changed_ticker = make_ticker("BTCUSDT")
        changed_ticker["lastPrice"] = "200"
        second = analyze_market_data("BTCUSDT", candles, changed_ticker)

        self.assertNotEqual(first["price"], second["price"])
        self.assertEqual(first["signal_id"], second["signal_id"])


class MarketFeedTests(unittest.TestCase):
    def test_refresh_and_review_persist_without_placing_an_order(self) -> None:
        klines = make_klines()

        def fake_fetch(url: str):
            parsed = urlparse(url)
            symbol = parse_qs(parsed.query)["symbol"][0]
            if parsed.path.endswith("/klines"):
                return klines
            return make_ticker(symbol)

        with tempfile.TemporaryDirectory() as state_dir:
            feed = BinanceMarketFeed(
                state_dir=state_dir,
                fetch_json=fake_fetch,
            )
            snapshot = feed.refresh_once()
            self.assertEqual(snapshot["status"], "live")
            self.assertIn("BTCUSDT", snapshot["symbols"])

            signal_id = snapshot["symbols"]["BTCUSDT"]["signal_id"]
            review = feed.record_review(
                "BTCUSDT",
                signal_id,
                "approve",
                "Reviewed manually",
            )
            self.assertFalse(review["order_placed"])
            self.assertEqual(feed.snapshot()["reviews"][-1]["decision"], "approve")
            with open(f"{state_dir}/market_reviews.jsonl", encoding="utf-8") as saved:
                self.assertIn('"order_placed": false', saved.read())

            with self.assertRaisesRegex(ValueError, "changed"):
                feed.record_review("BTCUSDT", "old-signal", "approve")

    def test_failed_refresh_keeps_last_data_and_marks_it_stale(self) -> None:
        fail = False

        def fake_fetch(url: str):
            nonlocal fail
            if fail:
                raise OSError("feed unavailable")
            parsed = urlparse(url)
            symbol = parse_qs(parsed.query)["symbol"][0]
            return make_klines() if parsed.path.endswith("/klines") else make_ticker(symbol)

        with tempfile.TemporaryDirectory() as state_dir:
            feed = BinanceMarketFeed(state_dir=state_dir, fetch_json=fake_fetch)
            initial = feed.refresh_once()
            prior_signal = initial["symbols"]["BTCUSDT"]["signal_id"]
            fail = True
            snapshot = feed.refresh_once()
            self.assertEqual(snapshot["status"], "stale")
            self.assertEqual(snapshot["symbols"]["BTCUSDT"]["status"], "stale")
            self.assertEqual(snapshot["symbols"]["BTCUSDT"]["price"], 116.0)
            self.assertIn("feed unavailable", snapshot["symbols"]["BTCUSDT"]["error"])
            with self.assertRaisesRegex(ValueError, "stale"):
                feed.record_review("BTCUSDT", prior_signal, "approve")


if __name__ == "__main__":
    unittest.main()
