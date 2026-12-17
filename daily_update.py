import sys, time
import pandas as pd
import yfinance as yf

PRICES = "data/prices.parquet"
CHUNK, PAUSE = 50, 3
KEEP_DAYS = 800                      # calendar days of history to keep

old = pd.read_parquet(PRICES)
symbols = sorted(old["Symbol"].unique())

def fetch_chunk(tickers, retries=4):
    for i in range(retries):
        try:
            df = yf.download(tickers, period="10d", group_by="ticker",
                             auto_adjust=True, threads=False, progress=False)
            if not df.empty:
                return df
        except Exception as e:
            print("  retry", i + 1, e)
        time.sleep(10 * (i + 1))
    return None

def to_long(df, tickers):
    parts = []
    for t in tickers:
        if isinstance(df.columns, pd.MultiIndex):
            if t not in df.columns.get_level_values(0):
                continue
            sub = df[t]
        else:
            sub = df
        sub = sub.dropna(how="all").copy()
        if sub.empty:
            continue
        sub["Symbol"] = t
        parts.append(sub.reset_index())
    return pd.concat(parts) if parts else None

chunks = [symbols[i:i + CHUNK] for i in range(0, len(symbols), CHUNK)]
new_parts, failed = [], 0
for n, tickers in enumerate(chunks):
    print(f"chunk {n + 1}/{len(chunks)}")
    raw = fetch_chunk(tickers)
    if raw is None:
        failed += 1
        continue
    out = to_long(raw, tickers)
    if out is not None:
        new_parts.append(out)
    time.sleep(PAUSE)

if failed or not new_parts:
    print(f"{failed} chunks failed. Nothing saved; rerun later.")
    sys.exit(1)

df = pd.concat([old] + new_parts)
df = (df.drop_duplicates(["Date", "Symbol"], keep="last")   # new data wins
        .sort_values(["Symbol", "Date"]))
df = df[df["Date"] >= df["Date"].max() - pd.Timedelta(days=KEEP_DAYS)]

for c in ["Open", "High", "Low", "Close"]:
    df[c] = df[c].astype("float32")
df.to_parquet(PRICES, index=False, compression="zstd")
print("latest date:", df["Date"].max().date(), "|", len(df), "rows,",
      df["Symbol"].nunique(), "stocks")