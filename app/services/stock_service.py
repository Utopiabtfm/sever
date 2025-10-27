# # app/services/stock_service.py
# import yfinance as yf
# from datetime import datetime, timedelta
# import pandas as pd
# from pykrx import stock
# from typing import List, Dict, Any, Optional

# # ----------------------------------
# # Helper: 날짜 계산 (영업일 기준)
# # ----------------------------------
# def get_recent_trading_day(offset_days: int = 0) -> str:
#     """오늘 또는 최근 영업일(주말 보정) YYYYMMDD"""
#     today = datetime.today()
#     while today.weekday() >= 5:  # 토(5), 일(6)
#         today -= timedelta(days=1)
#     if offset_days:
#         today -= timedelta(days=offset_days)
#         while today.weekday() >= 5:
#             today -= timedelta(days=1)
#     return today.strftime("%Y%m%d")


# # ----------------------------------
# # 국내 주식: 현재가
# # ----------------------------------
# def get_kr_price(code: str) -> Optional[Dict[str, Any]]:
#     try:
#         today = get_recent_trading_day()
#         df = stock.get_market_ohlcv_by_date(today, today, code)
#         if df.empty:
#             today = get_recent_trading_day(1)
#             df = stock.get_market_ohlcv_by_date(today, today, code)
#         close = int(df["종가"].iloc[-1])
#         open_ = int(df["시가"].iloc[-1])
#         change = close - open_
#         change_percent = round(change / open_ * 100, 2)
#         name = stock.get_market_ticker_name(code)
#         market = "KOSPI" if code.startswith(("0", "1", "5")) else "KOSDAQ"
#         return {
#             "code": code,
#             "name": name,
#             "market": market,
#             "price": close,
#             "change": change,
#             "changePercent": change_percent,
#             "currency": "KRW",
#         }
#     except Exception as e:
#         print(f"[get_kr_price] Error: {e}")
#         return None


# # ----------------------------------
# # 해외 주식: 현재가 (yfinance)
# # ----------------------------------
# def get_us_price(ticker: str) -> Optional[Dict[str, Any]]:
#     try:
#         t = yf.Ticker(ticker)
#         info = t.info
#         price = info.get("regularMarketPrice") or info.get("previousClose")
#         prev_close = info.get("previousClose") or price
#         change = price - prev_close
#         change_percent = round(change / prev_close * 100, 2) if prev_close else 0
#         return {
#             "code": ticker.upper(),
#             "name": info.get("shortName", ticker),
#             "market": info.get("exchange", "NASDAQ"),
#             "price": round(price, 2),
#             "change": round(change, 2),
#             "changePercent": change_percent,
#             "currency": "USD",
#         }
#     except Exception as e:
#         print(f"[get_us_price] Error: {e}")
#         return None


# # ----------------------------------
# # 국내/해외 공통 히스토리 (days 기준)
# # ----------------------------------
# def get_history(code: str, days: int = 14, market: str = "KOR") -> Optional[Dict[str, Any]]:
#     try:
#         end = datetime.today()
#         start = end - timedelta(days=days * 2)  # 여유 기간 (휴일 포함)
#         if market == "KOR":
#             start_str = start.strftime("%Y%m%d")
#             end_str = end.strftime("%Y%m%d")
#             df = stock.get_market_ohlcv_by_date(start_str, end_str, code)
#             if df.empty:
#                 return {"code": code, "currency": "KRW", "items": [], "stats": None}
#             df = df.reset_index()
#             df["date"] = df["날짜"].dt.strftime("%Y-%m-%d")
#             df["close"] = df["종가"].astype(float)
#             df = df[["date", "close"]]
#         else:  # 해외
#             t = yf.Ticker(code)
#             hist = t.history(period=f"{days * 2}d", interval="1d")
#             if hist.empty:
#                 return {"code": code, "currency": "USD", "items": [], "stats": None}
#             df = hist.reset_index()
#             df["date"] = df["Date"].dt.strftime("%Y-%m-%d")
#             df["close"] = df["Close"].astype(float)
#             df = df[["date", "close"]]

#         df = df.tail(days)
#         y_min, y_max = df["close"].min(), df["close"].max()
#         return {
#             "code": code,
#             "currency": "KRW" if market == "KOR" else "USD",
#             "items": df.to_dict(orient="records"),
#             "stats": {"yMin": float(y_min), "yMax": float(y_max)},
#         }
#     except Exception as e:
#         print(f"[get_history] Error: {e}")
#         return {"code": code, "items": [], "stats": None}


# # ----------------------------------
# # 국내/해외 종목 검색 (심플 매칭)
# # ----------------------------------
# def search_stocks(keyword: str) -> List[Dict[str, Any]]:
#     try:
#         result = []
#         keyword = keyword.strip()
#         tickers = stock.get_market_ticker_list()
#         for code in tickers:
#             name = stock.get_market_ticker_name(code)
#             if keyword in name:
#                 p = get_kr_price(code)
#                 if p:
#                     result.append(p)
#         return result[:10]
#     except Exception as e:
#         print(f"[search_stocks] Error: {e}")
#         return []
