from pydantic import BaseModel
from typing import List

class Stock(BaseModel):
    code: str
    name: str
    market: str
    price: float
    change: float
    changePercent: float

class SearchResponse(BaseModel):
    items: List[Stock]
