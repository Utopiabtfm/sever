# app/routers/users.py
from fastapi import APIRouter, HTTPException
from app.services.supabase_client import supabase

router = APIRouter(prefix="/api/v1/users", tags=["users"])

@router.get("/")
def get_users():
    """전체 유저 목록 조회"""
    response = supabase.table("users").select("*").execute()
    if not response.data:
        raise HTTPException(status_code=404, detail="No users found")
    return response.data

@router.post("/")
def create_user(user: dict):
    """새 유저 추가"""
    response = supabase.table("users").insert(user).execute()
    return {"message": "User created successfully", "data": response.data}

@router.delete("/{user_id}")
def delete_user(user_id: str):
    """유저 삭제"""
    response = supabase.table("users").delete().eq("id", user_id).execute()
    return {"message": f"User {user_id} deleted", "data": response.data}
