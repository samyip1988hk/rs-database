import pandas as pd

px = pd.read_parquet("data/prices.parquet",
                     columns=["Date", "Symbol", "Close", "Volume"])
close = (px.pivot(index="Date", columns="Symbol", values="Close")
           .sort_index().ffill(limit=5))
vol = px.pivot(index="Date", columns="Symbol", values="Volume").sort_index()

def ret(n):
    return close / close.shift(n) - 1

# IBD-style weighting: latest 3 months counts double
score = 0.4 * ret(63) + 0.2 * ret(126) + 0.2 * ret(189) + 0.2 * ret(252)
score = score.drop(columns="SPY", errors="ignore")   # benchmark isn't ranked

# percentile across all stocks on each date, scaled to 1-99
rating = (score.rank(axis=1, pct=True) * 98 + 1).round()
rating = rating.dropna(how="all")

dollar_vol = (close * vol).rolling(50).mean().iloc[-1]

latest = pd.DataFrame({
    "RS": rating.iloc[-1],
    "Score": score.iloc[-1],
    "Close": close.iloc[-1],
    "AvgDollarVol50": dollar_vol,
}).dropna(subset=["RS"]).sort_values("RS", ascending=False)

latest.to_csv("data/rs_latest.csv")
rating.astype("float32").to_parquet("data/rs_history.parquet")

print("as of:", rating.index[-1].date())
print("stocks ranked:", len(latest), "| days of RS history:", len(rating))
print(latest.head(10))