import os
import sys

# Ensure UTF-8 output encoding on Windows consoles
try:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='backslashreplace')
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8', errors='backslashreplace')
except Exception:
    pass

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from backend.config import settings
from backend import instagram_token
from backend.database import run_migrations
from backend.routes import router as api_router
from backend.admin import router as admin_router
from backend.library import router as library_router
from backend.discovery import router as discovery_router
from backend.recap import router as recap_router
from backend.discover import router as discover_router
from backend.sharing import router as sharing_router

# Create tables and add any newer columns
run_migrations()


def _instagram_maintenance():
    """Check on startup (including cold starts), then while this worker is awake."""
    import time
    from backend import instagram_menu
    from backend.routes import send_missed_replies, CATCH_UP_EVERY
    while True:
        try:
            instagram_token.maintain_token()
        except Exception as error:
            print(f"[Instagram Token] Maintenance failed: {type(error).__name__}")
        if settings.META_APP_SECRET and os.getenv("INSTAGRAM_MENU_ACCOUNT"):
            try:
                instagram_menu.setup_menu()
            except instagram_menu.MenuError as error:
                print(f"[Instagram Menu] {error}", flush=True)
            except Exception as error:
                print(f"[Instagram Menu] {type(error).__name__}", flush=True)
        time.sleep(CATCH_UP_EVERY.total_seconds())
        try:
            send_missed_replies()
        except Exception as error:
            print(f"[DM Pause] Catch-up failed: {type(error).__name__}: {error}")


if settings.INSTAGRAM_PAGE_ACCESS_TOKEN:
    import threading
    try:
        instagram_token.sync_token()
    except Exception as error:
        print(f"[Instagram Token] Startup restore failed: {type(error).__name__}")
    threading.Thread(target=_instagram_maintenance, name="instagram-maintenance", daemon=True).start()

if not settings.META_APP_SECRET:
    print("[Security] META_APP_SECRET is not set: Instagram webhook signatures are NOT verified. Set it in production.")

app = FastAPI(
    title="ReelDex - Instagram Reel Transcription & DM Automation Engine",
    description="Extracts audio, transcribes Instagram Reels with Whisper, and handles Meta DM Webhooks.",
    version="1.0.0"
)

from fastapi.middleware.gzip import GZipMiddleware

# GZip compression (compresses JSON payloads 5x faster)
app.add_middleware(GZipMiddleware, minimum_size=500)

# CORS configuration
_origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()] or ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=False,  # bearer tokens, not cookies
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "token"],
)

# Include API Router
app.include_router(api_router, prefix="/api")
app.include_router(admin_router, prefix="/api")
app.include_router(library_router, prefix="/api")
app.include_router(discovery_router, prefix="/api")
app.include_router(recap_router, prefix="/api")
app.include_router(discover_router, prefix="/api")
app.include_router(sharing_router, prefix="/api")

@app.get("/privacy")
def privacy_policy():
    return {
        "title": "Privacy Policy for ReelDex",
        "access": "DM notes are private. A share link exposes selected public Instagram links and creator handles only. Anyone with the link can view them until you revoke it. Revoking does not remove copies already saved elsewhere. Offline reading is optional and stores recently opened summaries on the device until removed, signed out or switched to another account.",
        "discover": "Community rankings are optional for Instagram-linked accounts. Only new, completed saves after joining count. Moderators can review popular public links. Results require at least five participating accounts. Leaving removes your contributions from all months. To request removal, send the public link through Feedback.",
        "recap": "Repeat opens are counted privately per reel in UTC minute intervals for monthly recaps in your chosen time zone. Deleting a reel removes its counts. Story images are generated on your device and are never published automatically.",
        "discovery": "Saved searches, last opened dates, dismissals and snoozes are private to your account. Saved chats keep their source selection and checklist progress. Similarity uses existing reel text and tools.",
        "personal": "Reel favourites, notes, checklist progress, saved steps and tool preferences sync with your account. Your private notes are searchable in your vault and excluded from Ask Dex prompts.",
        "usage": "This browser remembers recent reel IDs for your account. We count daily search outcomes and answer ratings without storing queries or account IDs in these counters.",
        "description": "ReelDex processes Instagram messages and saves reels, transcripts, and summaries in your vault. We keep non-playable audio fingerprints with supported reels and delete the temporary audio after processing. Only when you request music identification do we send fingerprints to Shazam and save matches with the reel. We do not retain audio or fingerprints from clips you choose for a lookup. We do not sell your information.",
        "contact": "support@reeldex.io"
    }

@app.get("/terms")
def terms_of_service():
    return {
        "title": "Terms of Service for ReelDex",
        "description": "By using ReelDex, you agree to transcribe public media for personal use.",
        "contact": "support@reeldex.io"
    }

@app.get("/health")
def health_check():
    return {"status": "ok", "service": "ReelDex.io Engine"}


@app.get("/health/instagram")
def instagram_health():
    from fastapi.responses import JSONResponse
    ready = instagram_token.healthy()
    return JSONResponse({"ok": ready}, status_code=200 if ready else 503,
                        headers={"Cache-Control": "no-store"})

# Serve Frontend static build if present
frontend_dist = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend", "dist")
if os.path.exists(frontend_dist):
    app.mount("/assets", StaticFiles(directory=os.path.join(frontend_dist, "assets")), name="assets")
    
    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        if full_path in {"favicon.ico", "favicon-32.png", "tab.png", "apple-touch-icon.png",
                         "sw.js", "manifest.webmanifest", "icon-192.png", "offline.html"}:
            return FileResponse(os.path.join(frontend_dist, full_path))
        index_path = os.path.join(frontend_dist, "index.html")
        if os.path.exists(index_path):
            return FileResponse(index_path)
        return {"message": "ReelDex API is running."}
else:
    @app.get("/")
    def root():
        return {
            "status": "online",
            "service": "ReelDex.io API Engine",
            "webhook_endpoint": "/api/webhook/instagram"
        }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host=settings.HOST, port=settings.PORT, reload=settings.DEBUG)
