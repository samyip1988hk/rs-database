import sys, time
import pandas as pd
import yfinance as yf

PRICES = "data/prices.parquet"
CHUNK, PAUSE = 50, 3
KEEP_DAYS = 800
TOL = 0.001            # Close differs by >0.1% => history was re-adjusted
MIN_COVERAGE = 0.95    # share of active tickers that must have the latest date

def naive(s):
    return pd.to_datetime(s).dt.tz_localize(None)

old = pd.read_parquet(PRICES)
old["Date"] = naive(old["Date"])
symbols = sorted(old["Symbol"].unique())
old_max = old["Date"].max()
active = set(old.loc[old["Date"] == old_max, "Symbol"])

def fetch_chunk(tickers, period, retries=4):
    for i in range(retries):
        try:
            df = yf.download(tickers, period=period, group_by="ticker",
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

def download(tickers_list, period):
    parts, failed = [], 0
    chunks = [tickers_list[i:i + CHUNK] for i in range(0, len(tickers_list), CHUNK)]
    for n, tickers in enumerate(chunks):
        print(f"[{period}] chunk {n + 1}/{len(chunks)}")
        raw = fetch_chunk(tickers, period)
        if raw is None:
            failed += 1
            continue
        out = to_long(raw, tickers)
        if out is not None:
            parts.append(out)
        time.sleep(PAUSE)
    if failed or not parts:
        print(f"{failed} chunks failed. Nothing saved; rerun later.")
        sys.exit(1)
    df = pd.concat(parts)
    df["Date"] = naive(df["Date"])
    return df

# 1) last 10 days for everyone
new = download(symbols, "10d")

# 2) find tickers whose history Yahoo has re-adjusted (split / dividend)
ov = old.merge(new[["Date", "Symbol", "Close"]], on=["Date", "Symbol"],
               suffixes=("_old", "_new"))
ov = ov[ov["Close_old"] > 0]
bad = sorted(ov.loc[(ov["Close_new"] / ov["Close_old"] - 1).abs() > TOL,
                    "Symbol"].unique())
print(len(bad), "tickers re-adjusted:", bad[:20])

# 3) re-download full history for those tickers and replace all their old rows
if bad:
    full = download(bad, "2y")
    old = old[~old["Symbol"].isin(bad)]
    new = pd.concat([new[~new["Symbol"].isin(bad)], full])

# 4) merge, dedupe (new wins), trim
df = pd.concat([old, new])
df = (df.drop_duplicates(["Date", "Symbol"], keep="last")
        .sort_values(["Symbol", "Date"]))
df = df[df["Date"] >= df["Date"].max() - pd.Timedelta(days=KEEP_DAYS)]

# 5) coverage check before saving
last = df["Date"].max()
have = set(df.loc[df["Date"] == last, "Symbol"])
coverage = len(active & have) / max(len(active), 1)
print(f"coverage on {last.date()}: {coverage:.1%}")
if coverage < MIN_COVERAGE:
    print("Too many tickers missing the latest date. Nothing saved.")
    sys.exit(1)

for c in ["Open", "High", "Low", "Close"]:
    df[c] = df[c].astype("float32")
df.to_parquet(PRICES, index=False, compression="zstd")
print("latest date:", last.date(), "|", len(df), "rows,",
      df["Symbol"].nunique(), "stocks")