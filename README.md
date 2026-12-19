# rs-database: file reference

Repo: github.com/samyip1988hk/rs-database (public). Default branch: main.
Purpose: a US stock price and relative-strength (RS) ranking database for mid-cap-and-above stocks, updated automatically each weekday after the US close and analysed in Google Colab.

## Branches
- `data`: the live data files, at top level (no folder). GitHub Actions replaces the whole branch with a single fresh commit each day, so it has no history. Always read live data from here.
- `main`: code, the workflow, and the stock universe list. Any data files on main are only an old snapshot; don't use them.

Raw URL patterns:
- Live data:     https://raw.githubusercontent.com/samyip1988hk/rs-database/data/<file>
- Code/universe: https://raw.githubusercontent.com/samyip1988hk/rs-database/main/<path>

## Live data files (data branch)

### prices.parquet
Daily price history in long format (one row per stock per trading day), covering roughly the last two years, plus SPY as the market benchmark.
- Columns: Date, Open, High, Low, Close, Volume, Symbol.
- Open, High, Low and Close are adjusted for splits and dividends. Volume is believed to be raw (not split-adjusted) and can be zero on some days.
- Symbols use Yahoo format (BRK-B, not BRK/B). Dates are timezone-naive.
- Recent IPOs have short history. Only tickers already in the file are updated; new listings are not added automatically.

### rs_latest.csv
Today's ranking: one row per stock that has enough history to be rated (SPY excluded), sorted strongest first.
- Columns: Symbol, RS (rating from 1 to 99), Score (the raw weighted return behind the rating, e.g. 1.43 = +143%), Close (latest adjusted close), AvgDollarVol50 (average daily dollar volume over the last 50 days, in USD, for liquidity screens).
- Many stocks tie at the top ratings, so sort by RS then Score.

### rs_history.parquet
The RS rating for every stock on each past date, for roughly the last year: dates as rows, one column per ticker, values 1 to 99, blank where there wasn't enough history. Use it to plot a stock's RS rating over time or see when it crossed a threshold.

## RS method (IBD / MarketSmith style)
Score is a weighted blend of the stock's returns over roughly 3, 6, 9 and 12 months, with the latest 3 months weighted most heavily. Each day, stocks are percentile-ranked against each other and scaled to 1-99. The ranking is relative to this universe only, so it differs from MarketSmith's. Exact weights and lookbacks are in rs_rank.py.

## Files on main
- data/universe.csv: Nasdaq screener export, filtered on the website to US stocks, mid cap and above. Columns: Symbol, Name, Last Sale (text), Net Change, % Change (text), Market Cap, Country, IPO Year, Volume, Sector, Industry. Sector and Industry have a few blanks. Symbols are in raw Nasdaq form (BRK/B, LEN.B); replace / . ^ with - before joining to the price files. A few entries (warrants) have no price data.
- fetch_prices.py: one-off backfill, downloaded in resumable chunks.
- daily_update.py: adds the latest days to prices.parquet. It detects stocks whose past prices were re-adjusted by splits or dividends and refreshes their full history. It saves nothing if the download is incomplete, so data never ends up half-updated.
- rs_rank.py: reads prices and writes rs_latest.csv and rs_history.parquet.
- .github/workflows/daily.yml: the weekday schedule (also runnable by hand). It runs the update and ranking and publishes the three data files to the data branch.
- .gitignore: local environment and temporary download folders.

## Not in the repo
Fundamentals, earnings dates, market cap history, float, short interest, and intraday data. Only daily OHLCV, the RS ratings, and the universe columns above.

## Known limitations
- If Yahoo blocks a run, the data stays at the previous day until the next successful run.
- The universe list is refreshed manually, not automatically.
- Delisted tickers drop out of rankings after a few days of stale prices.
