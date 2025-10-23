from pykrx import stock
import datetime as dt

def search_korean_stocks(query: str, limit=30):
    today = dt.datetime.today().strftime("%Y%m%d")
    tickers = stock.get_market_ticker_list(market="ALL")
    results = []

    for t in tickers:
        name = stock.get_market_ticker_name(t)
        if query not in name and query not in t:
            continue

        df = stock.get_market_ohlcv_by_date(today, today, t)
        if df.empty:
            continue
        row = df.iloc[0]
        close = float(row["종가"])
        open_ = float(row["시가"])
        change = close - open_
        change_pct = (change / open_) * 100 if open_ else 0

        results.append({
            "code": t,
            "name": name,
            "market": "KOSPI",
            "price": close,
            "change": change,
            "changePercent": change_pct
        })

        if len(results) >= limit:
            break

    return results
