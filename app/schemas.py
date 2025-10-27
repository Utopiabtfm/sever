# app/schemas.py
from typing import List, Dict, Optional
from pydantic import BaseModel, Field


# ---------- 공통 / Stock basic ----------

class StockItem(BaseModel):
    code: str = Field(..., description="Ticker or stock code, e.g. '005930' or 'AAPL'")
    name: str = Field(..., description="Display name, e.g. '삼성전자' or 'Apple Inc.'")
    market: str = Field(..., description="Market label, e.g. 'KOSPI', 'KOSDAQ', 'NASDAQ'")
    price: float = Field(..., description="Latest trade/close price in native currency")
    change: float = Field(..., description="Absolute change from previous close")
    changePercent: float = Field(..., description="Percent change from previous close, e.g. -1.23 for -1.23%")
    # we do NOT include currency here because search results UI usually just shows price/change


class SearchResponse(BaseModel):
    keyword: str
    count: int
    items: List[StockItem]


# ---------- 단일 종목 현재가 ----------

class PriceResponse(BaseModel):
    code: str
    name: str
    market: str
    price: float
    change: float
    changePercent: float
    currency: str  # "KRW" or "USD"


# ---------- 히스토리 / 차트 ----------

class HistoryPoint(BaseModel):
    date: str   # "YYYY-MM-DD"
    close: float


class HistoryStats(BaseModel):
    yMin: float
    yMax: float


class HistoryResponse(BaseModel):
    code: str
    currency: str
    items: List[HistoryPoint]
    stats: Optional[HistoryStats] = None


# ---------- 상관관계 ----------

class CorrelatedStock(BaseModel):
    code: str
    name: str
    corr: float  # Pearson correlation coefficient [-1.0, 1.0]


class CorrelationResponse(BaseModel):
    base: str              # base code requested
    range: str             # '10D', '20D', etc.
    items: List[CorrelatedStock]


# ---------- 포트폴리오 스냅샷 ----------

class HoldingDetail(BaseModel):
    code: str
    name: str
    market: str
    quantity: float
    avgPrice: float
    currency: str
    currentPrice: float
    currentValue: float
    pnl: float
    pnlPercent: float
    todayChangePercent: float


class BreakdownSlice(BaseModel):
    code: str
    name: str
    weightPercent: float
    currentValue: float


class ValuationSummary(BaseModel):
    totalValue: float
    totalCost: float
    totalPnL: float
    totalPnLPercent: float
    todayPnL: float
    todayPnLPercent: float


class PortfolioResponse(BaseModel):
    valuation: ValuationSummary
    holdings: List[HoldingDetail]
    breakdown: List[BreakdownSlice]


# ---------- 포트폴리오 성과 (일별 변화율 % 차트) ----------

class DailyPoint(BaseModel):
    date: str            # "YYYY-MM-DD"
    value: float         # percent change vs baseline


class DailyPerfResponse(BaseModel):
    points: List[DailyPoint]


# ---------- 키워드/뉴스 태그 ----------

class KeywordItem(BaseModel):
    keyword: str
    score: float


class KeywordResponse(BaseModel):
    code: str
    items: List[KeywordItem]


# ---------- 헬스체크 ----------

class HealthResponse(BaseModel):
    status: str = "ok"
