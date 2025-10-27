# app/routers/users.py
from fastapi import APIRouter, HTTPException
from app.services.supabase_client import supabase

router = APIRouter(prefix="/api/v1/users", tags=["users"])

@router.post("/signup")
def signup_user(user: dict):
    """
    회원가입: 사용자 정보 + 보유 종목 + 관심 업종 저장
    """
    try:
        res = supabase.table("users").insert({
            "name": user.get("name"),
            "email": user.get("email"),
            "holdings": user.get("holdings", []),
            "interests": user.get("interests", []),
        }).execute()

        return {"status": "success", "data": res.data}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
