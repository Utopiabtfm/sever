# app/services/supabase_client.py
import os
from supabase import create_client, Client
from dotenv import load_dotenv

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

_supabase: Client | None = None


def get_supabase() -> Client | None:
    """지연 초기화: 키 없으면 None 반환 (서버는 계속 동작)"""
    global _supabase
    if _supabase is not None:
        return _supabase
    if SUPABASE_URL and SUPABASE_KEY:
        try:
            _supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
            return _supabase
        except Exception as e:
            print(f"[Supabase Init Error] {e}")
            return None
    else:
        print("[Supabase] Environment variables missing, skipping init.")
        return None

_supabase_instance = get_supabase()
supabase = _supabase_instance  # backward compatibility for existing imports