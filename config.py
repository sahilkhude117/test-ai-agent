import os
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Environment variables
    DISCORD_TOKEN: str = os.getenv("DISCORD_TOKEN", "")
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    SUPABASE_URL: str = os.getenv("SUPABASE_URL", "")
    SUPABASE_KEY: str = os.getenv("SUPABASE_KEY", "")
    
    # Database table names
    SERVICES_TABLE: str = os.getenv("SERVICES_TABLE", "services")
    SHOPS_TABLE: str = os.getenv("SHOPS_TABLE", "shops")
    TIME_SLOTS_TABLE: str = os.getenv("TIME_SLOTS_TABLE", "time_slots")
    APPOINTMENTS_TABLE: str = os.getenv("APPOINTMENTS_TABLE", "appointments")
    SHOP_SERVICES_VIEW: str = os.getenv("SHOP_SERVICES_VIEW", "shop_services_view")
    
    # RPC function names
    GET_AVAILABLE_DATES_RPC: str = os.getenv("GET_AVAILABLE_DATES_RPC", "get_available_dates")
    GET_AVAILABLE_TIME_SLOTS_RPC: str = os.getenv("GET_AVAILABLE_TIME_SLOTS_RPC", "get_available_time_slots")
    
    # Default timeout for views
    VIEW_TIMEOUT: int = int(os.getenv("VIEW_TIMEOUT", "300"))
    MAX_BUTTONS_PER_VIEW: int = int(os.getenv("MAX_BUTTONS_PER_VIEW", "25"))
    
    # OpenAI settings
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-3.5-turbo")
    OPENAI_MAX_TOKENS: int = int(os.getenv("OPENAI_MAX_TOKENS", "150"))
    OPENAI_TEMPERATURE: float = float(os.getenv("OPENAI_TEMPERATURE", "0.7"))