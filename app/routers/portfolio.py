from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from app.schemas import PortfolioResponse, DailyPerfResponse
from app.services.portfolio_service import (
    build_portfolio_snapshot,
    build_daily_performance,
)
import os
from datetime import datetime

# ✅ prefix를 "/api/v1/stocks" 로 변경 (중복 제거)
router = APIRouter(prefix="/api/v1/stocks", tags=["portfolio"])

# ==========================================
# 1️⃣ 포트폴리오 요약
# ==========================================
@router.get("/portfolio", response_model=PortfolioResponse)
def get_portfolio():
    try:
        return build_portfolio_snapshot()
    except Exception as e:
        print(f"❌ get_portfolio error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==========================================
# 2️⃣ 일별 수익률
# ==========================================
@router.get("/portfolio/performance", response_model=DailyPerfResponse)
def get_daily_performance():
    try:
        return build_daily_performance()
    except Exception as e:
        print(f"❌ get_daily_performance error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==========================================
# 3️⃣ 포트폴리오 영상 (로컬 파일 기반)
# ==========================================
VIDEO_DIR = os.path.join(os.getcwd(), "app", "data", "videos")

@router.get("/portfolio/video")
def get_portfolio_video():
    """
    최신 포트폴리오 브리핑 영상을 로컬 폴더(app/data/videos)에서 탐색하여
    프론트엔드에 영상 URL, 제목, 생성일 정보 제공
    """
    try:
        if not os.path.exists(VIDEO_DIR):
            os.makedirs(VIDEO_DIR, exist_ok=True)

        files = [f for f in os.listdir(VIDEO_DIR) if f.endswith(".mp4")]
        if not files:
            return {
                "videoUrl": None,
                "title": "영상 없음",
                "summary": "현재 저장된 포트폴리오 브리핑 영상이 없습니다.",
                "publishedAt": None,
            }

        files.sort(reverse=True)
        latest = files[0]
        video_path = os.path.join(VIDEO_DIR, latest)

        return {
            "videoUrl": f"http://127.0.0.1:8000/api/v1/stocks/portfolio/video/file/{latest}",
            "title": f"포트폴리오 브리핑 ({latest})",
            "summary": "오늘의 포트폴리오 종합 뉴스 기반 브리핑 영상입니다.",
            "publishedAt": datetime.fromtimestamp(os.path.getmtime(video_path)).isoformat(),
        }

    except Exception as e:
        print("[Portfolio Video Error]", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/portfolio/video/file/{filename}")
def stream_portfolio_video(filename: str):
    """
    실제 영상(mp4) 파일을 클라이언트로 스트리밍
    """
    file_path = os.path.join(VIDEO_DIR, filename)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="영상 파일을 찾을 수 없습니다.")
    return FileResponse(file_path, media_type="video/mp4")
