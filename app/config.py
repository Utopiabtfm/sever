from functools import lru_cache
from pydantic import BaseModel
import os

class Settings(BaseModel):
    supabase_url: str
    supabase_key: str
    cors_origins: list[str]

@lru_cache
def get_settings() -> Settings:
    from dotenv import load_dotenv
    load_dotenv()
    origins = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    return Settings(
        supabase_url=os.getenv("SUPABASE_URL", ""),
        supabase_key=os.getenv("SUPABASE_KEY", ""),
        cors_origins=[o.strip() for o in origins if o.strip()]
    )
