import io
import json
import os
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import arb_scanner


class FakeHttpResponse:
    def __init__(self, payload: dict, status: int = 200):
        self._raw = json.dumps(payload).encode("utf-8")
        self.status = status

    def read(self) -> bytes:
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class TestArbScanner(unittest.TestCase):
    def test_auth_routing_modes(self):
        with patch.dict(os.environ, {}, clear=True):
            c_prev = arb_scanner.ArbApiClient()
            self.assertEqual(c_prev.auth_mode, "preview")
            url, _ = c_prev.build_request("prediction-arb-live", {"clipUsd": 1000})
            self.assertIn("/v1/preview/prediction-arb-live", url)

        c_webin = arb_scanner.ArbApiClient(api_key="WEBIN_API_ABC")
        url, headers = c_webin.build_request("crypto-funding-pulse", {"symbol": "ETH"})
        self.assertIn("/v1/crypto-funding-pulse?symbol=ETH", url)
        self.assertEqual(headers["X-Webin-Api-Key"], "WEBIN_API_ABC")

        c_rapid = arb_scanner.ArbApiClient(rapidapi_key="RAPID_123")
        url, headers = c_rapid.build_request("prediction-arb-live", {})
        self.assertTrue(url.startswith(f"https://{arb_scanner.DEFAULT_RAPIDAPI_HOST}/v1/prediction-arb-live"))
        self.assertEqual(headers["X-RapidAPI-Key"], "RAPID_123")

    def test_scan_search_funding_cli(self):
        sample_scan = {
            "preview": True,
            "sample": {
                "ok": True,
                "summary": {
                    "totalMarketsScanned": 104,
                    "polymarketActiveScanned": 45,
                    "kalshiActiveScanned": 40,
                    "manifoldActiveScanned": 19,
                    "kalshiOrderbooksFetched": 6,
                    "realMoneyPairCount": 2,
                    "positiveNetEdgeCount": 2,
                },
                "opportunities": [
                    {
                        "pairId": "polymarket:1__kalshi:KXTEST",
                        "buyYesOn": "polymarket",
                        "buyNoOn": "kalshi",
                        "impliedCombinedCost": 0.94,
                        "kalshiFeeBps": 138,
                        "buyYesMarket": {"title": "Will Fed cut rates in Q1 2027?"},
                        "clipExecution": {
                            "usd100": {"netExecutableEdgeBps": 375, "expectedNetProfitUsd": 3.8},
                            "usd1000": {
                                "netExecutableEdgeBps": 376,
                                "expectedNetProfitUsd": 38.1,
                                "maxExecutableUsd": 30007.41,
                            },
                        },
                    }
                ],
            },
        }
        sample_search = {
            "preview": True,
            "sample": {
                "ok": True,
                "query": "bitcoin",
                "consensus": {
                    "simpleMeanPct": 30.71,
                    "weightedMeanPct": 28.25,
                    "spreadPct": 54.04,
                    "venuesWithMatches": ["polymarket", "kalshi", "manifold"],
                },
                "arbitrageSummary": {"realMoneyPairCount": 4},
                "markets": [
                    {
                        "venue": "polymarket",
                        "title": "Will Satoshi move any Bitcoin in 2026?",
                        "yesProbabilityPct": 1.55,
                        "liquidityUsd": 292085.15,
                        "volumeUsd": 21954651.11,
                    }
                ],
            },
        }
        sample_funding = {
            "preview": True,
            "sample": {
                "ok": True,
                "activeVenues": ["hyperliquid", "okx", "dydx", "bybit"],
                "totalPerpsTracked": 235,
                "sentiment": {"value": 6, "classification": "Extreme Fear"},
                "symbolDetail": {
                    "symbol": "BTC",
                    "markPriceUsd": 47320.4,
                    "markOracleBasisBps": -4.56,
                    "bestCarryStrategy": {
                        "action": "SHORT_HYPERLIQUID_LONG_DYDX",
                        "netCarryAprPct": 7.19,
                    },
                    "venues": {
                        "hyperliquid": {"aprPct": 7.15, "oiUsd": 2025458919.83},
                        "okx": {"aprPct": 1.58},
                        "dydx": {"aprPct": -0.04, "oiUsd": 6109346.84},
                        "bybit": {"aprPct": 5.0, "oiUsd": 3451798378.12},
                    },
                },
                "crossVenueArb": [
                    {
                        "symbol": "BTC",
                        "markPriceUsd": 47320.4,
                        "hyperliquidAprPct": 7.15,
                        "okxAprPct": 1.58,
                        "dydxAprPct": -0.04,
                        "bybitAprPct": 5.0,
                        "bestMultiVenueCarryAprPct": 7.19,
                        "bestCarryStrategy": {"action": "SHORT_HYPERLIQUID_LONG_DYDX"},
                    }
                ],
            },
        }

        def fake_urlopen(req, timeout=30):
            url = req.full_url if hasattr(req, "full_url") else str(req)
            if "hooks.example.com" in url:
                return FakeHttpResponse({"ok": True}, status=204)
            if "prediction-arb-live" in url:
                return FakeHttpResponse(sample_scan)
            if "prediction-market-odds" in url:
                return FakeHttpResponse(sample_search)
            if "crypto-funding-pulse" in url:
                return FakeHttpResponse(sample_funding)
            raise AssertionError(f"Unexpected URL: {url}")

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            for argv, needle in [
                (["--preview", "scan", "--webhook", "https://hooks.example.com/arb"], "+376 bps"),
                (["--preview", "search", "bitcoin"], "Satoshi"),
                (["--preview", "funding", "BTC"], "SHORT_HYPERLIQUID_LONG_DYDX"),
            ]:
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = arb_scanner.main(argv)
                self.assertEqual(rc, 0)
                self.assertIn(needle, buf.getvalue())


if __name__ == "__main__":
    unittest.main()
