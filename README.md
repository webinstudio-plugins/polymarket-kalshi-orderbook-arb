# Polymarket × Kalshi Orderbook VWAP Arbitrage & Perp Funding Scanner (`arb_scanner.py`)

[![CI](https://github.com/webinstudio-plugins/polymarket-kalshi-orderbook-arb/actions/workflows/ci.yml/badge.svg)](https://github.com/webinstudio-plugins/polymarket-kalshi-orderbook-arb/actions/workflows/ci.yml)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776ab)](https://www.python.org/)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-stdlib--only-10b981)](./arb_scanner.py)
[![Live Browser Radar](https://img.shields.io/badge/Try_Live-Browser_Arb_Radar-f59e0b)](https://webinstudio-plugins.github.io/webin-studio-products/arbitrage.html)
[![RapidAPI](https://img.shields.io/badge/RapidAPI-Prediction_Arb_API-0055da)](https://rapidapi.com/webinstudioplugins/api/prediction-market-arbitrage-perp-funding)
[![Polar Pro Key](https://img.shields.io/badge/All--Access_Pro_Key-%2419%2Fmo-6366f1)](https://buy.polar.sh/polar_cl_97McTbxJFyqKeW2kDPBGeaOxA2OtVDEKLjIZ00KV52K)

A **zero-dependency, stdlib-only Python CLI** that scans live **Polymarket × Kalshi v2 orderbook-backed arbitrage spreads** (calculating real **$100 and $1,000 clip VWAP net edge in bps** after Kalshi's curved taker fee `0.07 × P × (1 − P)`), searches cross-venue consensus odds, and tracks **4-venue perpetual futures funding carry** across **Hyperliquid, OKX, dYdX, and Bybit** (`235+` perps).

**Zero `pip install`. Zero signup.** Works out-of-the-box via live `/v1/preview/*` endpoints, and unlocks full top-20 orderbook arb pairs & arbitrary query filters automatically when `WEBIN_API_KEY` or `RAPIDAPI_KEY` is configured.

---

## 2-Second Quickstart (Zero Signup)

```bash
git clone https://github.com/webinstudio-plugins/polymarket-kalshi-orderbook-arb.git
cd polymarket-kalshi-orderbook-arb

# 1. Live Polymarket x Kalshi orderbook VWAP net-edge scanner
python arb_scanner.py scan

# 2. Cross-venue prediction market odds search (Polymarket / Kalshi / Manifold)
python arb_scanner.py search bitcoin

# 3. 4-Venue perp funding carry pulse (Hyperliquid / OKX / dYdX / Bybit)
python arb_scanner.py funding BTC

# 4. Pipe JSON into jq or send profitable arb alerts to Discord/Slack
python arb_scanner.py --json scan | jq '.sample.opportunities[0].clipExecution'
python arb_scanner.py scan --webhook https://discord.com/api/webhooks/...
```

---

## Why Orderbook VWAP Net Edge Matters

Naive midpoint scanners report phantom spreads that vanish once you cross the bid/ask or pay exchange taker fees. `arb_scanner.py` pulls live **Kalshi v2 orderbook depth** and **Polymarket CLOB bid/ask quotes**, computes exact **Kalshi curved taker fees** (`0.07 × P × (1 − P)`), and reports real executable `$100` and `$1,000` clip net edge (`netExecutableEdgeBps`), expected net USD profit, and maximum orderbook depth (`maxExecutableUsd`).

---

## Unlock Full Uncapped Scans

| Mode | Environment Variable | What You Unlock | Link |
| :--- | :--- | :--- | :--- |
| **Zero-Signup Preview (Default)** | *(none)* | Live top-2 Polymarket × Kalshi pairs, BTC 4-venue funding & Bitcoin odds | Built-in |
| **Polar All-Access Pro Key** | `WEBIN_API_KEY=WEBIN_API_...` | **$19/mo unlimited** across all 46 x402 Gateway APIs (top-20 arb pairs, custom `clipUsd`, any search keyword, all 235 perps) **+ SEC EDGAR API** | [Get Pro Key on Polar.sh](https://buy.polar.sh/polar_cl_97McTbxJFyqKeW2kDPBGeaOxA2OtVDEKLjIZ00KV52K) |
| **RapidAPI Hub** | `RAPIDAPI_KEY=...` | `$0` Basic / `$19` Pro / `$79` Ultra / `$199` Mega credit-card plans | [Subscribe on RapidAPI](https://rapidapi.com/webinstudioplugins/api/prediction-market-arbitrage-perp-funding) |
| **Live Browser Web App** | *(none)* | Zero-signup interactive Polymarket × Kalshi radar | [Open Arbitrage Radar](https://webinstudio-plugins.github.io/webin-studio-products/arbitrage.html) |

```bash
export WEBIN_API_KEY="WEBIN_API_..."
python arb_scanner.py scan --clip-usd 2500 --min-edge-bps 50 --limit 20
```

---

## Development & Tests

```bash
python -m unittest discover -s tests -v
```

Maintained by **Webin Studio** (`support@webinstudio.co.kr`) — [Product Portal](https://webinstudio-plugins.github.io/webin-studio-products/).
