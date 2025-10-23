# app/services/supabase_client.py
import os
from supabase import create_client, Client
from dotenv import load_dotenv

# .env 로드
load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError("❌ Supabase 환경 변수가 누락되었습니다. .env 파일 확인 필요")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
