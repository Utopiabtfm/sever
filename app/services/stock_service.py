# app/services/stock_service.py
from pykrx import stock
from datetime import datetime, timedelta

def get_price_history(code: str):
    end = datetime.now()
    start = end - timedelta(days=14)
    df = stock.get_market_ohlcv_by_date(start.strftime("%Y%m%d"), end.strftime("%Y%m%d"), code)
    df = df.reset_index()
    result = [
        {"date": d.strftime("%m/%d"), "price": int(row["종가"])}
        for d, row in df.iterrows()
    ]
    return result
