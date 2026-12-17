import os, time
import pandas as pd
import yfinance as yf

BASE = "data"
CHUNK, PAUSE = 50, 3
os.makedirs(f"{BASE}/chunks", exist_ok=True)

def clean(s):
    return str(s).strip().replace("/", "-").replace(".", "-").replace("^", "-")

symbols = ["SPY"] + (pd.read_csv(f"{BASE}/universe.csv")["Symbol"]
                     .dropna().map(clean).tolist())
symbols = list(dict.fromkeys(symbols))

def fetch_chunk(tickers, retries=4):
    for i in range(retries):
        try:
            df = yf.download(tickers, period="2y", group_by="ticker",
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
failed = 0
for n, tickers in enumerate(chunks):
    path = f"{BASE}/chunks/chunk_{n:03d}.parquet"
    if os.path.exists(path):
        continue
    print(f"chunk {n + 1}/{len(chunks)}")
    raw = fetch_chunk(tickers)
    if raw is None:
        print("  failed, rerun the script to retry")
        failed += 1
        continue
    out = to_long(raw, tickers)
    if out is not None:
        out.to_parquet(path, index=False)
    time.sleep(PAUSE)

if failed:
    print(f"{failed} chunks failed. Rerun before merging.")
else:
    files = sorted(f for f in os.listdir(f"{BASE}/chunks") if f.endswith(".parquet"))
    df = pd.concat([pd.read_parquet(f"{BASE}/chunks/{f}") for f in files])
    for c in ["Open", "High", "Low", "Close"]:
        df[c] = df[c].astype("float32")
    df.to_parquet(f"{BASE}/prices.parquet", index=False, compression="zstd")
    missing = sorted(set(symbols) - set(df["Symbol"]))
    print(len(df), "rows,", df["Symbol"].nunique(), "stocks")
    print("size MB:", round(os.path.getsize(f"{BASE}/prices.parquet") / 1e6, 1))
    print("missing:", len(missing), missing[:20])