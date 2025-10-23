# app/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import stocks, users

app = FastAPI(title="Stock App API", version="1.0.0", description="Supabase + FastAPI + PyKRX 통합 백엔드 API")

# ✅ CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(users.router)
app.include_router(stocks.router)

@app.get("/api/v1/health", tags=["default"])
def health_check():
    return {"status": "ok"}
