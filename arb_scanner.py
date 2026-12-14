#!/usr/bin/env python3
"""Polymarket x Kalshi Orderbook VWAP Arbitrage & 4-Venue Perp Funding Scanner CLI.

Zero external dependencies (Python 3.9+ stdlib only).
Works out-of-the-box in zero-signup --preview mode (/v1/preview/prediction-arb-live,
/v1/preview/prediction-market-odds, /v1/preview/crypto-funding-pulse), or unlocks
full uncapped scans automatically when WEBIN_API_KEY (Polar $19/mo All-Access) or
RAPIDAPI_KEY is configured.

Powered by Webin Studio x402 MCP Gateway v2.9.0:
  https://webinstudio-x402-mcp-gateway.thenthenthen.workers.dev
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

DIRECT_BASE_URL = "https://webinstudio-x402-mcp-gateway.thenthenthen.workers.dev"
DEFAULT_RAPIDAPI_HOST = "prediction-market-arbitrage-perp-funding.p.rapidapi.com"
RAPIDAPI_HUB_URL = "https://rapidapi.com/webinstudioplugins/api/prediction-market-arbitrage-perp-funding"
POLAR_PRO_URL = "https://buy.polar.sh/polar_cl_97McTbxJFyqKeW2kDPBGeaOxA2OtVDEKLjIZ00KV52K"
LIVE_RADAR_URL = "https://webinstudio-plugins.github.io/webin-studio-products/arbitrage.html"
USER_AGENT = "webinstudio-polymarket-kalshi-orderbook-arb/1.0.0 (+https://github.com/webinstudio-plugins/polymarket-kalshi-orderbook-arb)"


def configure_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def fmt_bps(val: Optional[float], signed: bool = True) -> str:
    if val is None:
        return "-"
    prefix = "+" if signed and val > 0 else ""
    return f"{prefix}{val:.0f} bps"


def fmt_usd(val: Optional[float], signed: bool = False) -> str:
    if val is None:
        return "-"
    sign = ""
    if val < 0:
        sign = "-"
        val = abs(val)
    elif signed and val > 0:
        sign = "+"
    if val >= 1_000_000_000:
        return f"{sign}${val / 1_000_000_000:.2f}B"
    if val >= 1_000_000:
        return f"{sign}${val / 1_000_000:.2f}M"
    if val >= 1_000:
        return f"{sign}${val / 1_000:.1f}K"
    return f"{sign}${val:,.2f}"


def fmt_pct(val: Optional[float], signed: bool = False) -> str:
    if val is None:
        return "-"
    prefix = "+" if signed and val > 0 else ""
    return f"{prefix}{val:.2f}%"


def truncate(text: Any, max_len: int) -> str:
    s = "-" if text is None else str(text).strip()
    if not s:
        return "-"
    if len(s) <= max_len:
        return s
    return s[: max(1, max_len - 3)] + "..."


def render_table(headers: List[str], rows: List[List[str]]) -> str:
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            if i < len(widths):
                widths[i] = max(widths[i], len(cell))
    sep = "+-" + "-+-".join("-" * w for w in widths) + "-+"
    lines = [
        sep,
        "| " + " | ".join(h.ljust(widths[i]) for i, h in enumerate(headers)) + " |",
        sep,
    ]
    if not rows:
        lines.append("| " + "No records returned".ljust(len(sep) - 4) + " |")
    else:
        for row in rows:
            padded = [
                (row[i] if i < len(row) else "").ljust(widths[i])
                for i in range(len(headers))
            ]
            lines.append("| " + " | ".join(padded) + " |")
    lines.append(sep)
    return "\n".join(lines)


class ArbApiClient:
    """Zero-dependency HTTP client for Webin Studio Prediction Arb & Perp Funding APIs."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        rapidapi_key: Optional[str] = None,
        rapidapi_host: Optional[str] = None,
        base_url: str = DIRECT_BASE_URL,
        force_preview: bool = False,
        timeout: int = 30,
    ) -> None:
        self.api_key = (api_key or os.environ.get("WEBIN_API_KEY") or "").strip()
        self.rapidapi_key = (rapidapi_key or os.environ.get("RAPIDAPI_KEY") or "").strip()
        self.rapidapi_host = (
            rapidapi_host or os.environ.get("RAPIDAPI_HOST") or DEFAULT_RAPIDAPI_HOST
        ).strip()
        self.base_url = base_url.rstrip("/")
        self.force_preview = force_preview
        self.timeout = timeout

    @property
    def auth_mode(self) -> str:
        if self.force_preview:
            return "preview"
        if self.api_key:
            return "webin_api_key"
        if self.rapidapi_key:
            return "rapidapi"
        return "preview"

    def build_request(self, endpoint: str, params: Dict[str, Any]) -> Tuple[str, Dict[str, str]]:
        clean_params = {k: str(v) for k, v in params.items() if v is not None and str(v) != ""}
        qs = urllib.parse.urlencode(clean_params)
        mode = self.auth_mode
        headers = {
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        }
        ep = endpoint.lstrip("/")
        if mode == "preview":
            url = f"{self.base_url}/v1/preview/{ep}"
        elif mode == "webin_api_key":
            url = f"{self.base_url}/v1/{ep}"
            headers["X-Webin-Api-Key"] = self.api_key
        else:
            url = f"https://{self.rapidapi_host}/v1/{ep}"
            headers["X-RapidAPI-Key"] = self.rapidapi_key
            headers["X-RapidAPI-Host"] = self.rapidapi_host

        if qs:
            url = f"{url}?{qs}"
        return url, headers

    def get(self, endpoint: str, params: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        url, headers = self.build_request(endpoint, params)
        req = urllib.request.Request(url, headers=headers, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")[:400]
            raise RuntimeError(f"HTTP {exc.code} from {url}: {body}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Network error contacting {url}: {exc.reason}") from exc

        payload = raw.get("sample") if isinstance(raw, dict) and isinstance(raw.get("sample"), dict) else raw
        return payload, raw


def print_upgrade_footer(client: ArbApiClient, note: str = "") -> None:
    if client.auth_mode != "preview":
        return
    extra = f" {note}" if note else ""
    print(
        f"\n[Preview Mode] Free zero-signup live sample.{extra} "
        "Unlock top-20 orderbook arb pairs, arbitrary query filters, custom clipUsd & all 235 perps:"
    )
    print(f"  - Polar $19/mo All-Access Pro Key (WEBIN_API_KEY): {POLAR_PRO_URL}")
    print(f"  - RapidAPI Prediction Arb Hub ($0/$19/$79/$199):   {RAPIDAPI_HUB_URL}")
    print(f"  - Live Browser Arbitrage Radar (Zero Signup):      {LIVE_RADAR_URL}")


def format_scan(payload: Dict[str, Any]) -> str:
    s = payload.get("summary") or {}
    lines = [
        "=== Polymarket x Kalshi Live Orderbook VWAP Arbitrage Scanner ===",
        (
            f"Scanned: {s.get('totalMarketsScanned', 0)} markets "
            f"(Poly {s.get('polymarketActiveScanned', 0)} / Kalshi {s.get('kalshiActiveScanned', 0)} / Manifold {s.get('manifoldActiveScanned', 0)}) | "
            f"Kalshi Books: {s.get('kalshiOrderbooksFetched', 0)} | "
            f"Real-Money Pairs: {s.get('realMoneyPairCount', 0)} | "
            f"Positive Net Edge: {s.get('positiveNetEdgeCount', 0)}"
        ),
    ]
    rows: List[List[str]] = []
    for opp in payload.get("opportunities") or []:
        clips = opp.get("clipExecution") or {}
        c100 = clips.get("usd100") or {}
        c1000 = clips.get("usd1000") or {}
        yes_mkt = opp.get("buyYesMarket") or {}
        route = f"YES:{opp.get('buyYesOn', '?')} / NO:{opp.get('buyNoOn', '?')}"
        rows.append([
            truncate(yes_mkt.get("title") or opp.get("pairId"), 34),
            route,
            f"${opp.get('impliedCombinedCost', 0):.3f}",
            fmt_bps(opp.get("kalshiFeeBps"), signed=False),
            f"{fmt_bps(c100.get('netExecutableEdgeBps'))} ({fmt_usd(c100.get('expectedNetProfitUsd'), True)})",
            f"{fmt_bps(c1000.get('netExecutableEdgeBps'))} ({fmt_usd(c1000.get('expectedNetProfitUsd'), True)})",
            fmt_usd(c1000.get("maxExecutableUsd")),
        ])
    lines.append(
        render_table(
            ["Market Pair (Buy YES Leg)", "Execution Route", "Cost", "Kalshi Fee", "$100 Clip VWAP", "$1,000 Clip VWAP", "Max Depth"],
            rows,
        )
    )
    return "\n".join(lines)


def format_search(payload: Dict[str, Any]) -> str:
    cons = payload.get("consensus") or {}
    arb = payload.get("arbitrageSummary") or {}
    lines = [
        f"=== Cross-Venue Prediction Market Odds Search: '{payload.get('query', '-')}' ===",
        (
            f"Venues: {', '.join(cons.get('venuesWithMatches') or [])} | "
            f"Mean Prob: {fmt_pct(cons.get('simpleMeanPct'))} (Weighted: {fmt_pct(cons.get('weightedMeanPct'))}) | "
            f"Spread: {fmt_pct(cons.get('spreadPct'))} | "
            f"Matched Real-Money Arb Pairs: {arb.get('realMoneyPairCount', 0)}"
        ),
    ]
    rows: List[List[str]] = []
    for m in payload.get("markets") or []:
        rows.append([
            str(m.get("venue") or "-"),
            truncate(m.get("title"), 44),
            fmt_pct(m.get("yesProbabilityPct") if m.get("yesProbabilityPct") is not None else (m.get("yesProbability", 0) * 100)),
            fmt_usd(m.get("liquidityUsd")),
            fmt_usd(m.get("volumeUsd")),
        ])
    lines.append(render_table(["Venue", "Market Title", "YES Prob", "Liquidity", "Total Vol"], rows))
    return "\n".join(lines)


def format_funding(payload: Dict[str, Any], requested_symbol: Optional[str] = None) -> str:
    sent = payload.get("sentiment") or {}
    detail = payload.get("symbolDetail") or {}
    venues = detail.get("venues") or {}
    best = detail.get("bestCarryStrategy") or {}

    lines = [
        f"=== 4-Venue Perp Funding Pulse ({', '.join(payload.get('activeVenues') or [])}) ===",
        (
            f"Perps Tracked: {payload.get('totalPerpsTracked', 0)} | "
            f"Fear & Greed: {sent.get('value', '-')} ({sent.get('classification', '-')})"
        ),
    ]

    if detail:
        lines.append(
            f"Focus Symbol: {detail.get('symbol', requested_symbol or 'BTC')} | "
            f"Mark: {fmt_usd(detail.get('markPriceUsd'))} | "
            f"Basis: {fmt_bps(detail.get('markOracleBasisBps'))} | "
            f"Best Carry: {best.get('action', '-')} ({fmt_pct(best.get('netCarryAprPct'), True)} APR)"
        )
        v_rows: List[List[str]] = []
        for venue_name in ["hyperliquid", "okx", "dydx", "bybit", "deribit"]:
            v = venues.get(venue_name)
            if not isinstance(v, dict):
                continue
            v_rows.append([
                venue_name.upper(),
                fmt_pct(v.get("aprPct"), signed=True),
                fmt_usd(v.get("oiUsd")),
            ])
        lines.append(render_table(["Venue", "Annualized Funding APR", "Open Interest"], v_rows))

    arb_rows: List[List[str]] = []
    for item in (payload.get("crossVenueArb") or [])[:8]:
        strat = item.get("bestCarryStrategy") or {}
        arb_rows.append([
            str(item.get("symbol") or "-"),
            fmt_usd(item.get("markPriceUsd")),
            fmt_pct(item.get("hyperliquidAprPct"), True),
            fmt_pct(item.get("okxAprPct"), True),
            fmt_pct(item.get("dydxAprPct"), True),
            fmt_pct(item.get("bybitAprPct"), True),
            fmt_pct(item.get("bestMultiVenueCarryAprPct"), True),
            str(strat.get("action") or item.get("arbBias") or "-"),
        ])
    if arb_rows:
        lines.append("\nTop Cross-Venue Perp Carry Spreads:")
        lines.append(
            render_table(
                ["Sym", "Mark", "HL APR", "OKX APR", "dYdX APR", "Bybit APR", "Best Carry", "Strategy"],
                arb_rows,
            )
        )
    return "\n".join(lines)


def build_webhook_payload(opportunities: List[Dict[str, Any]]) -> Dict[str, Any]:
    lines = ["**Polymarket x Kalshi Orderbook Arbitrage Alert (Webin Studio)**"]
    for opp in opportunities[:5]:
        c1000 = (opp.get("clipExecution") or {}).get("usd1000") or {}
        title = truncate((opp.get("buyYesMarket") or {}).get("title") or opp.get("pairId"), 60)
        lines.append(
            f"- **{title}**: YES `{opp.get('buyYesOn')}` / NO `{opp.get('buyNoOn')}` | "
            f"Net $1k Edge `{fmt_bps(c1000.get('netExecutableEdgeBps'))}` ({fmt_usd(c1000.get('expectedNetProfitUsd'), True)})"
        )
    msg = "\n".join(lines)
    return {"content": msg, "text": msg}


def send_webhook(webhook_url: str, opportunities: List[Dict[str, Any]], timeout: int = 15) -> int:
    body = json.dumps(build_webhook_payload(opportunities)).encode("utf-8")
    req = urllib.request.Request(
        webhook_url,
        data=body,
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return int(resp.status)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="arb_scanner.py",
        description="Polymarket x Kalshi Orderbook VWAP Arbitrage & 4-Venue Perp Funding CLI (stdlib-only).",
    )
    parser.add_argument("--preview", action="store_true", help="Force free zero-signup /v1/preview/* mode")
    parser.add_argument("--api-key", default=None, help="Webin Studio Pro API Key (or set WEBIN_API_KEY)")
    parser.add_argument("--rapidapi-key", default=None, help="RapidAPI Key (or set RAPIDAPI_KEY)")
    parser.add_argument("--rapidapi-host", default=None, help="Override RapidAPI host header")
    parser.add_argument("--base-url", default=DIRECT_BASE_URL, help="Override API origin URL")
    parser.add_argument("--timeout", type=int, default=30, help="HTTP timeout in seconds")
    parser.add_argument("--json", action="store_true", help="Print raw JSON output")

    sub = parser.add_subparsers(dest="command", required=True)

    p_scan = sub.add_parser("scan", help="Scan live Polymarket x Kalshi orderbook VWAP arbitrage opportunities")
    p_scan.add_argument("--clip-usd", type=float, default=1000, help="Execution clip size in USD (default: 1000)")
    p_scan.add_argument("--min-edge-bps", type=float, default=-1000, help="Min net executable edge bps")
    p_scan.add_argument("--limit", type=int, default=10, help="Max pairs to return")
    p_scan.add_argument("--webhook", default=None, help="Optional Discord/Slack webhook URL for profitable alerts")

    p_search = sub.add_parser("search", help="Search cross-venue prediction market consensus odds & spreads")
    p_search.add_argument("query", help="Topic keyword (e.g. bitcoin, fed, election, eth)")
    p_search.add_argument("--limit", type=int, default=10, help="Max markets per venue")

    p_fund = sub.add_parser("funding", help="Inspect 4-venue perp funding carry (Hyperliquid/OKX/dYdX/Bybit)")
    p_fund.add_argument("symbol", nargs="?", default="BTC", help="Perp symbol (default: BTC)")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    configure_stdout()
    parser = build_parser()
    args = parser.parse_args(argv)
    client = ArbApiClient(
        api_key=args.api_key,
        rapidapi_key=args.rapidapi_key,
        rapidapi_host=args.rapidapi_host,
        base_url=args.base_url,
        force_preview=args.preview,
        timeout=args.timeout,
    )

    try:
        if args.command == "scan":
            payload, raw = client.get(
                "prediction-arb-live",
                {"clipUsd": args.clip_usd, "minNetEdgeBps": args.min_edge_bps, "limit": args.limit},
            )
            if args.json:
                print(json.dumps(raw, indent=2))
            else:
                print(format_scan(payload))
                print_upgrade_footer(client)
            if args.webhook and payload.get("opportunities"):
                status = send_webhook(args.webhook, payload["opportunities"], timeout=args.timeout)
                if not args.json:
                    print(f"[Webhook] Delivered alert summary (HTTP {status}).")
            return 0

        if args.command == "search":
            payload, raw = client.get("prediction-market-odds", {"query": args.query, "limit": args.limit})
            if args.json:
                print(json.dumps(raw, indent=2))
            else:
                print(format_search(payload))
                note = (
                    f"(Free preview caches the live 'bitcoin' sample; requested '{args.query}'.)"
                    if args.query.strip().lower() != "bitcoin"
                    else ""
                )
                print_upgrade_footer(client, note=note)
            return 0

        if args.command == "funding":
            sym = args.symbol.upper()
            payload, raw = client.get("crypto-funding-pulse", {"symbol": sym})
            if args.json:
                print(json.dumps(raw, indent=2))
            else:
                print(format_funding(payload, requested_symbol=sym))
                note = (
                    f"(Free preview caches the live 'BTC' sample; requested '{sym}'.)"
                    if sym != "BTC"
                    else ""
                )
                print_upgrade_footer(client, note=note)
            return 0

        parser.error(f"Unknown command: {args.command}")
        return 2
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
