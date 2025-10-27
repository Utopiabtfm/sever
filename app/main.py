from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import stocks, portfolio, users
from app.schemas import HealthResponse

app = FastAPI(title="StockTrend API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ✅ 라우터 직접 등록 (중첩 금지)
app.include_router(stocks.router)
app.include_router(portfolio.router)
app.include_router(users.router)

@app.get("/api/v1/health", response_model=HealthResponse)
def health_check():
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
