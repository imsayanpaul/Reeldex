import os
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="allow")

    # App Settings
    APP_NAME: str = "ReelDex Engine"
    DEBUG: bool = False
    PORT: int = 8000
    HOST: str = "0.0.0.0"
    
    # Meta / Instagram Webhook Configuration
    # No default: without it set, the webhook verify handshake always fails
    META_VERIFY_TOKEN: str = ""
    INSTAGRAM_PAGE_ACCESS_TOKEN: Optional[str] = None
    META_APP_SECRET: Optional[str] = None
    
    # AI Keys (Groq is recommended & free, or OpenAI)
    GROQ_API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None
    
    # Frontend & Deployment
    FRONTEND_URL: str = "https://reeldex-io.vercel.app"
    # Comma-separated origins allowed to call the API ("*" = any; auth uses a
    # bearer token, not cookies, so credentials are never shared cross-site)
    CORS_ORIGINS: str = "*"
    # Comma-separated ReelDex user ids allowed to open the admin view (empty = nobody)
    ADMIN_USER_IDS: str = ""
    # Comma-separated ReelDex IDs for QA / demo accounts excluded from Discover.
    DISCOVER_TEST_USER_IDS: str = ""
    # Comma-separated Instagram usernames whose linked ReelDex account is an admin.
    # The username is only ever filled in from Instagram after DM pairing, so it can't be typed in.
    ADMIN_INSTAGRAM_USERNAMES: str = "imsayanpaul"
    # Helper in Vercel's Mumbai region for reels whose sound Instagram withholds from the
    # server's region (frontend/api/reel_audio.py). Off unless the secret is set on both sides.
    REEL_HELPER_SECRET: Optional[str] = None
    REEL_HELPER_URL: Optional[str] = None
    
    # Storage & Paths
    DATABASE_URL: str = "sqlite:///./reeldex.db"
    AUDIO_DIR: str = "./downloads/audio"

settings = Settings()

# Ensure download directory exists
os.makedirs(settings.AUDIO_DIR, exist_ok=True)
