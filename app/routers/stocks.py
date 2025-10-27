from fastapi import APIRouter, Query, HTTPException
from datetime import datetime, timedelta
from typing import List, Dict, Any
from functools import lru_cache
import os
import pandas as pd
import numpy as np
import yfinance as yf
from pykrx import stock

from app.services.supabase_client import get_supabase
from app.schemas import (
    SearchResponse,
    PriceResponse,
    HistoryResponse,
    CorrelationResponse,
    KeywordResponse,
)

router = APIRouter(prefix="/api/v1/stocks", tags=["stocks"])

# =========================================================
# 0. 공통 유틸
# =========================================================

def _last_business_day_str(offset_days: int = 0) -> str:
    d = datetime.today()
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    if offset_days:
        d -= timedelta(days=offset_days)
        while d.weekday() >= 5:
            d -= timedelta(days=1)
    return d.strftime("%Y%m%d")


def _infer_market_from_code(code: str) -> str:
    if code.isdigit() and len(code) == 6:
        first = code[0]
        if first in ["0", "1", "5"]:
            return "KOSPI"
        return "KOSDAQ"
    return "NASDAQ"


# =========================================================
# 1. 해외 주식 현재가 (yfinance)
# =========================================================

@router.get("/yf/price", response_model=PriceResponse)
def get_yf_stock_price(
    ticker: str = Query(..., description="해외 종목 코드 (예: AAPL, NVDA, TSM)")
):
    code = ticker.upper().split(",")[0].strip()
    try:
        t = yf.Ticker(code)
        info = t.info
        price = info.get("regularMarketPrice") or info.get("previousClose")
        prev_close = info.get("previousClose") or price
        if price is None:
            raise HTTPException(status_code=404, detail=f"No price for {code}")
        change = price - prev_close if prev_close else 0
        change_percent = round((change / prev_close) * 100, 2) if prev_close else 0
        return {
            "code": code,
            "name": info.get("shortName", code),
            "market": info.get("exchange", "NASDAQ"),
            "price": round(float(price), 2),
            "change": round(float(change), 2),
            "changePercent": change_percent,
            "currency": "USD",
        }
    except Exception as e:
        print(f"[yf/price] Error: {e}")
        raise HTTPException(status_code=500, detail="yfinance error")


# =========================================================
# 2. 해외 주식 히스토리 (yfinance)
# =========================================================

@router.get("/yf/history", response_model=HistoryResponse)
def get_yf_stock_history(
    ticker: str = Query(...),
    days: int = Query(14, ge=1, le=365),
):
    code = ticker.upper().split(",")[0].strip()
    try:
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=max(days * 2, 30))
        df = yf.download(code, start=start_date, end=end_date, interval="1d", progress=False)
        if df is None or df.empty:
            df = yf.download(code, period=f"{max(days * 2, 30)}d", interval="1d", progress=False)
        if df is None or df.empty:
            return {"code": code, "currency": "USD", "items": [], "stats": None}
        df = df.tail(days)
        items = [{"date": idx.strftime("%Y-%m-%d"), "close": round(val, 2)} for idx, val in df["Close"].items()]
        closes = [i["close"] for i in items]
        return {
            "code": code,
            "currency": "USD",
            "items": items,
            "stats": {"yMin": min(closes), "yMax": max(closes)},
        }
    except Exception as e:
        print(f"[yf/history] Error: {e}")
        return {"code": code, "currency": "USD", "items": [], "stats": None}


# =========================================================
# 3. 국내 주식 현재가 (pykrx)
# =========================================================

@router.get("/price", response_model=PriceResponse)
def get_price(code: str = Query(...)):
    code = code.strip()
    try:
        name = stock.get_market_ticker_name(code)
        if not name:
            raise HTTPException(status_code=404, detail="invalid code")

        today_key = _last_business_day_str(0)
        df = stock.get_market_ohlcv_by_date(today_key, today_key, code)
        if df is None or df.empty:
            prev_key = _last_business_day_str(1)
            df = stock.get_market_ohlcv_by_date(prev_key, prev_key, code)
        if df is None or df.empty:
            raise HTTPException(status_code=404, detail="no price data")

        close_price = float(df["종가"].iloc[-1])
        open_price = float(df["시가"].iloc[-1])
        change_val = close_price - open_price
        change_pct = round((change_val / open_price) * 100, 2) if open_price else 0.0

        return {
            "code": code,
            "name": name,
            "market": _infer_market_from_code(code),
            "price": round(close_price, 2),
            "change": round(change_val, 2),
            "changePercent": change_pct,
            "currency": "KRW",
        }
    except Exception as e:
        print(f"[price] Error: {e}")
        raise HTTPException(status_code=500, detail="krx error")


# =========================================================
# 4. 국내 주식 히스토리 (pykrx)
# =========================================================

@router.get("/history", response_model=HistoryResponse)
def get_stock_history(code: str = Query(...), days: int = Query(14, ge=1, le=365)):
    code = code.strip()
    try:
        end_dt = datetime.today()
        start_dt = end_dt - timedelta(days=days * 2)
        df = stock.get_market_ohlcv_by_date(start_dt.strftime("%Y%m%d"), end_dt.strftime("%Y%m%d"), code)
        if df is None or df.empty:
            return {"code": code, "currency": "KRW", "items": [], "stats": None}
        df = df.tail(days).reset_index()
        df["date"] = df["날짜"].dt.strftime("%Y-%m-%d")
        items = [{"date": d, "close": round(float(c), 2)} for d, c in zip(df["date"], df["종가"])]
        closes = [it["close"] for it in items]
        return {"code": code, "currency": "KRW", "items": items, "stats": {"yMin": min(closes), "yMax": max(closes)}}
    except Exception as e:
        print(f"[history] Error: {e}")
        return {"code": code, "currency": "KRW", "items": [], "stats": None}


# =========================================================
# 5. 통합 종목 검색 (핵심 수정)
# =========================================================

@router.get("/search", response_model=SearchResponse)
def search_stocks(
    keyword: str = Query(..., description="이름 또는 코드 검색 (예: 삼성, AAPL)"),
    limit: int = Query(30, ge=1, le=50),
):
    """
    ✅ 프론트엔드 SearchScreen 과 완벽히 호환되는 검색 API
    """
    keyword = keyword.strip()
    items: List[Dict[str, Any]] = []

    # ✅ 1. 국내 종목
    try:
        for code in stock.get_market_ticker_list():
            try:
                name = stock.get_market_ticker_name(code)
                if keyword in code or keyword.lower() in name.lower():
                    price_info = get_price(code)
                    items.append(price_info)
                    if len(items) >= limit:
                        break
            except Exception:
                continue
    except Exception as e:
        print(f"[search_stocks:KRX] {e}")

    # ✅ 2. 해외 종목
    try:
        sym = keyword.upper().split(",")[0].strip()
        us_price = get_yf_stock_price(sym)
        if isinstance(us_price, dict):
            items.append(us_price)
    except Exception as e:
        print(f"[search_stocks:US] {e}")

    # ✅ 중복 제거
    deduped = {it["code"]: it for it in items}
    final_items = list(deduped.values())[:limit]

    return {"keyword": keyword, "count": len(final_items), "items": final_items}

# =========================================================
# 6. 상관관계 분석
# =========================================================

@router.get("/correlation", response_model=CorrelationResponse)
def correlation_api(
    code: str = Query(..., description="기준 종목 코드 (예: 005930 or AAPL)"),
    days: int = Query(30, ge=5, le=60, description="분석 기간(일수)"),
    top_n: int = Query(10, ge=3, le=20, description="상위 n개만 반환"),
):
    """
    단일 기간(days) 기준으로 상관계수 높은 종목을 뽑아서
    CorrelationResponse 형태로 반환:
    {
      base,
      range: "30D",
      items: [ {code,name,corr}, ... ]
    }
    """

    base_code = code.strip().upper()
    is_kor = base_code.isdigit() and len(base_code) == 6

    end_dt = datetime.now()
    start_dt = end_dt - timedelta(days=days + 10)

    def load_kr_prices(tickers: List[str]) -> pd.DataFrame:
        s, e = start_dt.strftime("%Y%m%d"), end_dt.strftime("%Y%m%d")
        data = pd.DataFrame()
        for t in tickers:
            try:
                df = stock.get_market_ohlcv_by_date(s, e, t)
                if df is not None and not df.empty:
                    data[t] = df["종가"]
            except Exception:
                continue
        return data.tail(days)

    def load_us_prices(tickers: List[str]) -> pd.DataFrame:
        data = pd.DataFrame()
        for t in tickers:
            try:
                df = yf.download(t, start=start_dt, end=end_dt, progress=False)
                if df is not None and not df.empty:
                    data[t] = df["Close"]
            except Exception:
                continue
        return data.tail(days)

    # 풀 티커 풀 (시장별)
    if is_kor:
        # 시가총액 상위 150종목 뽑기
        try:
            today_key = _last_business_day_str(0)
            kospi = stock.get_market_cap_by_ticker(today_key, market="KOSPI")
            kosdaq = stock.get_market_cap_by_ticker(today_key, market="KOSDAQ")
            all_kr = pd.concat([kospi, kosdaq])
            pool_codes = (
                all_kr.sort_values("시가총액", ascending=False)
                .head(150)
                .index.tolist()
            )
        except Exception as e:
            print("[correlation_api] market cap fallback:", e)
            pool_codes = stock.get_market_ticker_list()[:100]

        if base_code not in pool_codes:
            pool_codes.append(base_code)

        prices_df = load_kr_prices(pool_codes)
        name_lookup = {
            c: stock.get_market_ticker_name(c) or c
            for c in pool_codes
        }

    else:
        pool_codes = [
            # 대표 미국 종목 세트
            "AAPL","MSFT","GOOGL","AMZN","META","TSLA","NVDA","NFLX","INTC","AMD",
            "JPM","BAC","WFC","GS","C","UNH","PFE","JNJ","V","MA","KO","PEP","PG",
            "MCD","HD","NKE","SBUX","TGT","LLY","MRK","ABBV","CAT","GE","HON","UPS"
        ]
        if base_code not in pool_codes:
            pool_codes.append(base_code)

        prices_df = load_us_prices(pool_codes)

        # yfinance로 이름 매핑
        name_lookup = {}
        for c in pool_codes:
            try:
                name_lookup[c] = yf.Ticker(c).info.get("shortName", c)
            except Exception:
                name_lookup[c] = c

    # 유효성 체크
    if prices_df is None or prices_df.empty:
        raise HTTPException(status_code=404, detail="no price data for correlation")
    if base_code not in prices_df.columns:
        raise HTTPException(status_code=404, detail="base code not found in price frame")

    # 상관계수 계산
    # 수익률(pct_change) 기반 상관으로 노이즈 줄임
    corr_series = prices_df.pct_change().dropna().corr()[base_code].dropna()

    # 자기 자신 제외하고 절대값 높은 순
    corr_pairs = (
        corr_series.drop(labels=[base_code], errors="ignore")
        .sort_values(ascending=False)
        .head(top_n)
    )

    items = []
    for other_code, corr_val in corr_pairs.items():
        items.append({
            "code": other_code,
            "name": name_lookup.get(other_code, other_code),
            "corr": round(float(corr_val), 4),
        })

    return {
        "base": base_code,
        "range": f"{days}D",
        "items": items,
    }


# =========================================================
# 7. 뉴스 키워드 (Supabase)
# =========================================================

@router.get("/keywords", response_model=KeywordResponse)
def keywords(code: str = Query(..., description="주식 코드 (예: 005930, AAPL)")):
    """
    관련 키워드 상위 목록. Supabase 없으면 빈 목록 반환.
    KeywordResponse 구조:
    { "code": "...", "items": [ { "keyword": "...", "score": 0.87 }, ... ] }
    """
    sb = get_supabase()
    if sb is None:
        # Supabase를 설정 안 했어도 전체 서버는 죽지 않게 한다.
        return {"code": code, "items": []}

    try:
        # news_keywords 테이블은 { code, keyword, score or count } 구조라고 가정.
        res = (
            sb.table("news_keywords")
            .select("*")
            .eq("code", code)
            .order("count", desc=True)
            .limit(30)
            .execute()
        )

        rows = res.data or []
        cleaned = []
        for r in rows:
            kw = r.get("keyword") or r.get("term") or ""
            score = r.get("score") or r.get("count") or 0
            cleaned.append({"keyword": kw, "score": float(score)})

        return {"code": code, "items": cleaned}

    except Exception as e:
        print(f"[keywords] Supabase query error: {e}")
        # 안전하게 빈 결과 반환
        return {"code": code, "items": []}
