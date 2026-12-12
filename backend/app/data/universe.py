"""Instrument universe: major Indian indices and large-cap stocks (plus two US stocks).

`yahoo` is the Yahoo Finance ticker; `base` is only used to generate the offline DEMO dataset
(it is an approximate starting level for the synthetic series, not a real quote).
"""

INDICES = [
    {"symbol": "NIFTY50", "name": "NIFTY 50", "yahoo": "^NSEI", "sector": "Index", "base": 24000, "vol": 0.009},
    {"symbol": "SENSEX", "name": "S&P BSE SENSEX", "yahoo": "^BSESN", "sector": "Index", "base": 79500, "vol": 0.009},
    {"symbol": "BANKNIFTY", "name": "NIFTY BANK", "yahoo": "^NSEBANK", "sector": "Index", "base": 51500, "vol": 0.011},
    {"symbol": "NASDAQ", "name": "NASDAQ Composite", "yahoo": "^IXIC", "sector": "Index", "base": 18000, "vol": 0.012},
]

STOCKS = [
    {"symbol": "RELIANCE", "name": "Reliance Industries Ltd", "sector": "Energy", "base": 2850, "vol": 0.014},
    {"symbol": "TCS", "name": "Tata Consultancy Services Ltd", "sector": "IT", "base": 3900, "vol": 0.013},
    {"symbol": "HDFCBANK", "name": "HDFC Bank Ltd", "sector": "Banking", "base": 1640, "vol": 0.013},
    {"symbol": "INFY", "name": "Infosys Ltd", "sector": "IT", "base": 1480, "vol": 0.015},
    {"symbol": "ICICIBANK", "name": "ICICI Bank Ltd", "sector": "Banking", "base": 1180, "vol": 0.014},
    {"symbol": "HINDUNILVR", "name": "Hindustan Unilever Ltd", "sector": "FMCG", "base": 2450, "vol": 0.011},
    {"symbol": "ITC", "name": "ITC Ltd", "sector": "FMCG", "base": 465, "vol": 0.012},
    {"symbol": "SBIN", "name": "State Bank of India", "sector": "Banking", "base": 810, "vol": 0.017},
    {"symbol": "BHARTIARTL", "name": "Bharti Airtel Ltd", "sector": "Telecom", "base": 1550, "vol": 0.014},
    {"symbol": "KOTAKBANK", "name": "Kotak Mahindra Bank Ltd", "sector": "Banking", "base": 1780, "vol": 0.014},
    {"symbol": "LT", "name": "Larsen & Toubro Ltd", "sector": "Infrastructure", "base": 3600, "vol": 0.015},
    {"symbol": "AXISBANK", "name": "Axis Bank Ltd", "sector": "Banking", "base": 1150, "vol": 0.016},
    {"symbol": "BAJFINANCE", "name": "Bajaj Finance Ltd", "sector": "Financial Services", "base": 7000, "vol": 0.018},
    {"symbol": "ASIANPAINT", "name": "Asian Paints Ltd", "sector": "Consumer", "base": 2900, "vol": 0.013},
    {"symbol": "MARUTI", "name": "Maruti Suzuki India Ltd", "sector": "Automobile", "base": 12000, "vol": 0.015},
    {"symbol": "EICHERMOT", "name": "Eicher Motors Ltd", "sector": "Automobile", "base": 4800, "vol": 0.018},
    {"symbol": "SUNPHARMA", "name": "Sun Pharmaceutical Industries Ltd", "sector": "Pharma", "base": 1700, "vol": 0.014},
    {"symbol": "TITAN", "name": "Titan Company Ltd", "sector": "Consumer", "base": 3400, "vol": 0.015},
    {"symbol": "WIPRO", "name": "Wipro Ltd", "sector": "IT", "base": 540, "vol": 0.016},
    {"symbol": "HCLTECH", "name": "HCL Technologies Ltd", "sector": "IT", "base": 1700, "vol": 0.015},
    {"symbol": "ULTRACEMCO", "name": "UltraTech Cement Ltd", "sector": "Infrastructure", "base": 11000, "vol": 0.014},
    {"symbol": "NTPC", "name": "NTPC Ltd", "sector": "Energy", "base": 360, "vol": 0.016},
    {"symbol": "ONGC", "name": "Oil & Natural Gas Corporation Ltd", "sector": "Energy", "base": 280, "vol": 0.019},
    {"symbol": "POWERGRID", "name": "Power Grid Corporation of India Ltd", "sector": "Energy", "base": 320, "vol": 0.014},
    {"symbol": "AAPL", "name": "Apple Inc.", "sector": "Global Tech", "base": 225, "vol": 0.016, "exchange": "NASDAQ", "yahoo": "AAPL"},
    {"symbol": "MSFT", "name": "Microsoft Corporation", "sector": "Global Tech", "base": 420, "vol": 0.015, "exchange": "NASDAQ", "yahoo": "MSFT"},
]

for s in STOCKS:
    s.setdefault("exchange", "NSE")
    s.setdefault("yahoo", f"{s['symbol']}.NS")
for i in INDICES:
    i["exchange"] = "INDEX"

ALL = {x["symbol"]: x for x in INDICES + STOCKS}
STOCK_SYMBOLS = [s["symbol"] for s in STOCKS]
INDEX_SYMBOLS = [i["symbol"] for i in INDICES]


def info(symbol: str) -> dict | None:
    return ALL.get(symbol.upper().strip())
