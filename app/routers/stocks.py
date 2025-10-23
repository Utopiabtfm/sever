# app/routers/stocks.py
from fastapi import APIRouter, Query, HTTPException
from pykrx import stock
from datetime import datetime, timedelta
from typing import List
import pandas as pd
from app.services.supabase_client import supabase

router = APIRouter(prefix="/api/v1/stocks", tags=["stocks"])


# ✅ 1. 개별 종목 현재가 조회
@router.get("/price")
def get_price(code: str = Query(..., description="주식 코드 (예: 005930)")):
    """
    특정 종목의 현재가 및 기본 정보 반환
    """
    try:
        name = stock.get_market_ticker_name(code)
        if not name:
            raise HTTPException(status_code=404, detail="해당 코드 없음")

        today = datetime.today()
        date_str = today.strftime("%Y%m%d")

        df = stock.get_market_ohlcv_by_ticker(date_str)

        # ⚠️ 장이 열리지 않은 날은 전 거래일 데이터로 대체
        if df is None or df.empty or code not in df.index:
            prev_date = stock.get_nearest_business_day_in_a_week(today.strftime("%Y%m%d"), prev=True)
            df = stock.get_market_ohlcv_by_ticker(prev_date)

        if df is None or df.empty or code not in df.index:
            raise HTTPException(status_code=404, detail="데이터를 찾을 수 없습니다")

        row = df.loc[code]

        open_price = int(row["시가"])
        close_price = int(row["종가"])
        change = close_price - open_price
        change_percent = round((change / open_price) * 100, 2) if open_price else 0

        return {
            "code": code,
            "name": name,
            "price": close_price,
            "change": change,
            "changePercent": change_percent,
            "high": int(row["고가"]),
            "low": int(row["저가"]),
            "volume": int(row["거래량"]),
            "value": int(row["거래대금"]),
            "date": date_str,
        }

    except Exception as e:
        print("❌ /price Error:", e)
        raise HTTPException(status_code=500, detail=str(e))


# ✅ 2. 최근 2주 주가 히스토리
@router.get("/history")
def get_stock_history(
    code: str = Query(..., description="종목코드 (예: 005930)"),
    days: int = Query(14, ge=1, le=365, description="조회 일수"),
    pad: float = Query(0.05, ge=0.0, le=0.3, description="Y축 패딩 비율 (0~0.3)")
):
    """최근 N일 종가 데이터 + 통계치(min/max/avg)를 반환"""
    try:
        end = datetime.now()
        start = end - timedelta(days=days)

        df = stock.get_market_ohlcv_by_date(
            start.strftime("%Y%m%d"),
            end.strftime("%Y%m%d"),
            code
        )
        if df is None or df.empty:
            return {"code": code, "items": [], "stats": None}

        df = df.reset_index()
        date_col = df.columns[0]             # 보통 '날짜'
        df[date_col] = pd.to_datetime(df[date_col])

        items = [
            {"date": row[date_col].strftime("%Y-%m-%d"), "close": int(row["종가"])}
            for _, row in df.iterrows()
        ]

        closes = [it["close"] for it in items]
        mn, mx = min(closes), max(closes)
        span = max(1, mx - mn)
        # 백엔드에서 패딩 적용한 추천 범위도 함께 내려줌
        y_min = max(0, int(mn - span * pad))
        y_max = int(mx + span * pad)

        return {
            "code": code,
            "items": items,
            "stats": {
                "min": mn,
                "max": mx,
                "avg": round(sum(closes) / len(closes), 2),
                "suggestedYMin": y_min,
                "suggestedYMax": y_max,
                "count": len(items)
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ✅ 3. 주식 검색 API
@router.get("/search")
def search_stocks(keyword: str = Query(..., description="주식명 또는 코드 검색")):
    """주식명으로 종목 검색"""
    try:
        tickers = stock.get_market_ticker_list()
        matched = [
            {"code": t, "name": stock.get_market_ticker_name(t)}
            for t in tickers if keyword in stock.get_market_ticker_name(t)
        ]
        return {"keyword": keyword, "count": len(matched), "results": matched[:10]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ✅ 4. 전체 시장 당일 시세 (간단 조회용)
@router.get("/today")
def get_today_prices():
    """오늘 전체 주식 시세 (상위 10개만 예시 반환)"""
    try:
        today = datetime.today().strftime("%Y%m%d")
        df = stock.get_market_ohlcv_by_ticker(today)
        return df.reset_index().head(10).to_dict(orient="records")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ✅ 5. 기간별 OHLCV 데이터 (차트용)
@router.get("/ohlcv")
def get_ohlcv(
    code: str = Query(..., description="종목코드 (예: 005930)"),
    range: str = Query("1M", description="1D|1W|1M|3M|6M|1Y|3Y"),
    adj: bool = Query(True, description="수정주가 여부")
):
    """기간별 시세 (일봉 단위)"""
    try:
        today = datetime.today()
        delta = {"1D":1, "1W":7, "1M":30, "3M":90, "6M":180, "1Y":365, "3Y":365*3}.get(range.upper(), 30)
        start = (today - timedelta(days=delta)).strftime("%Y%m%d")
        end = today.strftime("%Y%m%d")

        df = stock.get_market_ohlcv_by_date(start, end, code, adjusted=adj)
        if df is None or df.empty:
            raise HTTPException(status_code=404, detail="데이터 없음")

        out = [
            {"date": idx.strftime("%Y-%m-%d"),
             "open": int(r["시가"]), "high": int(r["고가"]),
             "low": int(r["저가"]), "close": int(r["종가"]),
             "volume": int(r["거래량"])}
            for idx, r in df.iterrows()
        ]
        return {"code": code, "name": stock.get_market_ticker_name(code), "items": out}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ✅ 6. 상관계수 계산
@router.post("/correlation")
def correlation(
    codes: List[str],
    range: str = "3M",
    adj: bool = True
):
    """여러 종목 간 수익률 상관계수"""
    try:
        today = datetime.today()
        delta = {"1M":30,"3M":90,"6M":180,"1Y":365}.get(range.upper(), 90)
        start = (today - timedelta(days=delta)).strftime("%Y%m%d")
        end = today.strftime("%Y%m%d")

        frames = []
        for c in codes:
            df = stock.get_market_ohlcv_by_date(start, end, c, adjusted=adj)[["종가"]].rename(columns={"종가": c})
            frames.append(df)
        merged = pd.concat(frames, axis=1).dropna()
        corr = merged.pct_change().dropna().corr().round(3)
        return {"range": range, "matrix": corr.to_dict()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ✅ 7. 뉴스 키워드 (Supabase 예시)
@router.get("/keywords")
def keywords(code: str):
    """뉴스 키워드 예시 (Supabase 연동)"""
    res = supabase.table("news_keywords").select("*").eq("code", code).order("count", desc=True).limit(30).execute()
    return {"code": code, "items": res.data or []}
