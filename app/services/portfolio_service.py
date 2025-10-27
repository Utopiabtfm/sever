from datetime import datetime, timedelta
from typing import Dict, List
import yfinance as yf
from pykrx import stock
import pandas as pd
import traceback

# ----------------------------------------------------------
# 🔸 보유 종목 목록 (샘플 포트폴리오)
# ----------------------------------------------------------
HOLDINGS = [
    {"name": "AAPL", "market": "NASDAQ", "ticker": "AAPL", "quantity": 5000, "avgPrice": 190.0},
    {"name": "TSLA", "market": "NASDAQ", "ticker": "TSLA", "quantity": 6000, "avgPrice": 250.0},
    {"name": "GOOGL", "market": "NASDAQ", "ticker": "GOOGL", "quantity": 3000, "avgPrice": 140.0},
    {"name": "SK하이닉스", "market": "KOSPI", "code": "000660", "quantity": 8000, "avgPrice": 174000},
    {"name": "삼성전자", "market": "KOSPI", "code": "005930", "quantity": 505, "avgPrice": 82000},
]

# ----------------------------------------------------------
# 🔸 현재가 가져오기 (KRX / YF 자동 보정)
# ----------------------------------------------------------
def _get_current_price(market: str, symbol: str) -> float:
    try:
        if market in ("KOSPI", "KOSDAQ"):
            for i in range(7):
                check_day = (datetime.today() - timedelta(days=i)).strftime("%Y%m%d")
                df = stock.get_market_ohlcv_by_date(check_day, check_day, symbol)
                if df is not None and not df.empty:
                    price = float(df["종가"].iloc[-1])
                    print(f"✅ KRX {symbol} 가격({check_day}): {price}")
                    return price
            print(f"⚠️ KRX 최근 7일 종가 없음 ({symbol})")
            return 0.0
        else:
            t = yf.Ticker(symbol)
            try:
                price = (
                    getattr(t, "fast_info", {}).get("last_price")
                    or t.info.get("regularMarketPrice")
                    or t.info.get("previousClose")
                )
            except Exception:
                hist = t.history(period="1d")
                if not hist.empty:
                    price = hist["Close"].iloc[-1]
                else:
                    price = None
            print(f"✅ YF {symbol} 가격: {price}")
            return float(price) if price else 0.0
    except Exception as e:
        print(f"❌ _get_current_price 실패 ({symbol}): {e}")
        traceback.print_exc()
        return 0.0

# ----------------------------------------------------------
# 🔸 히스토리 데이터 (기간별 종가)
# ----------------------------------------------------------
def _get_history(market: str, symbol: str, start_date: str = "2025-07-01") -> List[Dict]:
    try:
        start = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.now()
        if market in ("KOSPI", "KOSDAQ"):
            df = stock.get_market_ohlcv_by_date(start.strftime("%Y%m%d"), end.strftime("%Y%m%d"), symbol)
            if df is None or df.empty:
                return []
            df = df.reset_index()
            df["날짜"] = pd.to_datetime(df["날짜"], errors="coerce")
            return [{"date": r["날짜"].strftime("%Y-%m-%d"), "close": float(r["종가"])} for _, r in df.iterrows()]
        else:
            t = yf.Ticker(symbol)
            hist = t.history(start=start, end=end, interval="1d")
            if hist.empty:
                return []
            hist = hist.reset_index()
            hist["Date"] = pd.to_datetime(hist["Date"], errors="coerce")
            return [{"date": r["Date"].strftime("%Y-%m-%d"), "close": float(r["Close"])} for _, r in hist.iterrows()]
    except Exception as e:
        print(f"⚠️ _get_history 실패 ({symbol}): {e}")
        traceback.print_exc()
        return []

# ----------------------------------------------------------
# ✅ 포트폴리오 스냅샷
# ----------------------------------------------------------
def build_portfolio_snapshot() -> Dict:
    """
    현재 보유 종목별 평가금액 / 수익률 요약을 '원화 기준'으로 만들어서 리턴.
    - KOSPI/KOSDAQ: 이미 KRW
    - NASDAQ 등 해외: USD 금액을 환율로 KRW 변환
    """
    # 환율 (임시 하드코딩. 나중에 API나 DB에서 가져오면 여기만 바꾸면 됨)
    USD_KRW = 1380.0

    total_assets_krw = 0.0        # 전체 평가액 (원화 합산)
    total_investment_krw = 0.0    # 전체 매수원금 (원화 합산)

    holdings_out = []   # 프론트에 내려줄 holdings[]
    breakdown_out = []  # 프론트 pie 차트용 breakdown[]

    for h in HOLDINGS:
        code_or_ticker = h.get("code") or h.get("ticker")
        market = h["market"]

        # 현재가 (market에 따라 KRW 또는 USD일 것)
        current_price = _get_current_price(market, code_or_ticker)

        avg_price = h["avgPrice"]   # 이 값도 시장 통화 기준(국내면 원, 미국이면 달러라고 가정)
        qty = h["quantity"]

        # 시장 통화로 계산한 평가금액/투자원금
        invest_native = avg_price * qty          # 매수원금 (해당 통화)
        now_val_native = current_price * qty     # 현재 평가액 (해당 통화)

        # -> 원화로 환산
        if market in ("KOSPI", "KOSDAQ"):
            invest_krw = invest_native
            now_val_krw = now_val_native
            current_price_krw = current_price
        else:
            # 해외 (NASDAQ 등)
            invest_krw = invest_native * USD_KRW
            now_val_krw = now_val_native * USD_KRW
            current_price_krw = current_price * USD_KRW

        profit_krw = now_val_krw - invest_krw
        profit_rate = (profit_krw / invest_krw * 100) if invest_krw else 0.0

        holdings_out.append({
            "code": code_or_ticker,
            "name": h["name"],
            "market": market,
            "quantity": qty,
            "avgPrice": round(avg_price, 2),          # 원본 통화 단가 (정보용)
            "currency": "KRW" if market in ("KOSPI", "KOSDAQ") else "USD",
            # ⚠ 프론트가 쓰는 건 아래 세 값들 (이미 KRW 환산된 값)
            "currentPrice": round(current_price_krw, 2),   # 원화 환산 현재가
            "currentValue": round(now_val_krw, 2),         # 원화 환산 평가액
            "pnl": round(profit_krw, 2),                   # 원화 기준 손익액
            "pnlPercent": round(profit_rate, 2),
            "todayChangePercent": 0.0,                     # TODO: 나중에 일일변동률 넣을 자리
        })

        total_assets_krw += now_val_krw
        total_investment_krw += invest_krw

    # 비중 계산 (원화 기준 평가액으로 퍼센트)
    for h in holdings_out:
        ratio = (h["currentValue"] / total_assets_krw * 100) if total_assets_krw > 0 else 0.0
        breakdown_out.append({
            "code": h["code"],
            "name": h["name"],
            "weightPercent": round(ratio, 2),
            "currentValue": h["currentValue"],  # 이미 KRW
        })

    total_profit_krw = total_assets_krw - total_investment_krw
    total_profit_rate = (
        (total_profit_krw / total_investment_krw * 100)
        if total_investment_krw
        else 0.0
    )

    valuation_out = {
        "totalValue": round(total_assets_krw, 2),        # 전체 평가액 (원화)
        "totalCost": round(total_investment_krw, 2),     # 총 투자원금 (원화)
        "totalPnL": round(total_profit_krw, 2),          # 총 손익 (원화)
        "totalPnLPercent": round(total_profit_rate, 2),  # 총 손익률 %
        "todayPnL": 0.0,
        "todayPnLPercent": 0.0,
    }

    return {
        "valuation": valuation_out,
        "holdings": holdings_out,
        "breakdown": breakdown_out,
    }

# ----------------------------------------------------------
# ✅ 일별 수익률
# ----------------------------------------------------------
def build_daily_performance(start_date="2025-07-01") -> Dict:
    print("🔹 [build_daily_performance] 실행")
    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.now()
    days = (end - start).days + 1

    date_labels = [(start + timedelta(days=i)).strftime("%m/%d") for i in range(days)]
    daily_totals = [0.0 for _ in range(days)]

    for h in HOLDINGS:
        code_or_ticker = h.get("code") or h.get("ticker")
        market = h["market"]
        history = _get_history(market, code_or_ticker, start_date=start_date)
        closes = [d["close"] for d in history]
        for i in range(min(len(closes), days)):
            daily_totals[i] += closes[i] * h["quantity"]

    points = []
    for i in range(1, days):
        prev, curr = daily_totals[i - 1], daily_totals[i]
        change_pct = ((curr - prev) / prev) * 100 if prev > 0 else 0.0
        points.append({"date": date_labels[i], "value": round(change_pct, 2)})

    avg_change = sum(p["value"] for p in points) / len(points) if points else 0
    last_change = points[-1]["value"] if points else 0

    return {
        "points": points,
        "summary": {"avgChange": round(avg_change, 2), "lastChange": round(last_change, 2), "days": days},
    }
