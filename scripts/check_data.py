import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from meridiano import data

u = data.build_universe()
for s in u["stocks"]:
    if s["sector"] == "Tecnología":
        print(s["ticker"], round(s["pe"], 2))
a = data.get_asset("AAPL")
print("AAPL pe", a["pe"], "median", a["stats"]["valuation"][0]["sectorMedian"], "pct", a["stats"]["valuation"][0]["percentile"])
print("tags", a["tags"])
print("signals", [x["text"] for x in a["signals"]])
print("health", a["health"]["total"], a["health"]["pillars"])
print("fair", a["fairValueDetail"]["label"], a["fairValueDetail"]["base"], a["fairValueDetail"]["low"], a["fairValueDetail"]["high"])
print("news", len(a["news"]), "peers", [p["ticker"] for p in a["peers"]])
print("beta AAPL", round(a["beta"], 3), "vol", round(a["volatility"], 3), "dd", round(a["maxDrawdown"], 3))

for ticker in ["SPX", "NDX", "VWCE", "EUNA", "BTC", "GOLD", "EURUSD", "US10Y", "AAPL", "JPM", "TEF.MC"]:
    d = data.get_asset(ticker)
    print(ticker, "beta", round(d["beta"], 3), "vol", round(d["volatility"], 3), "ret1y", round(d["ret1y"], 3), "dd", round(d["maxDrawdown"], 3))

print("sort none last:")
s = data.get_screener({}, sort="dividendYield", order="desc")["results"]
print([(x["ticker"], x["dividendYield"]) for x in s[-5:]])
print("count", len(s))
