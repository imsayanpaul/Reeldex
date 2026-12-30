from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base
from sqlalchemy.orm import sessionmaker
from backend.config import settings

# Build engine with appropriate settings for SQLite vs PostgreSQL
connect_args = {}
engine_kwargs = {}

if "sqlite" in settings.DATABASE_URL:
    connect_args = {"check_same_thread": False, "timeout": 30.0}
else:
    # PostgreSQL: enable connection health checks and pool recycling
    engine_kwargs = {
        "pool_pre_ping": True,
        "pool_recycle": 300,
        "pool_size": 5,
        "max_overflow": 10,
    }

def _normalize_url(url: str) -> str:
    """Use the installed psycopg2 driver whatever scheme the host gives us
    (postgres://, postgresql://, postgresql+psycopg://)."""
    for prefix in ("postgres://", "postgresql://", "postgresql+psycopg://"):
        if url.startswith(prefix):
            return "postgresql+psycopg2://" + url[len(prefix):]
    return url


engine = create_engine(
    _normalize_url(settings.DATABASE_URL),
    connect_args=connect_args,
    **engine_kwargs
)

if "sqlite" in settings.DATABASE_URL:
    try:
        from sqlalchemy import text
        with engine.connect() as conn:
            conn.execute(text("PRAGMA journal_mode=WAL;"))
            conn.execute(text("PRAGMA synchronous=NORMAL;"))
            conn.commit()
    except Exception as e:
        print(f"[DB Init]: {e}")

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Columns added after the first release. Each ALTER runs in its own transaction
# and fails harmlessly when the column already exists (SQLite has no IF NOT EXISTS).
_ADDED_COLUMNS = [
    ("webhook_events", "reel_id", "INTEGER"),
    ("saved_chats", "scope", "JSON"),
    ("reel_personal", "opened_at", "TIMESTAMP"),
    ("reel_personal", "dismissed", "BOOLEAN"),
    ("reel_personal", "snoozed_until", "TIMESTAMP"),
    ("reels", "collection_id", "INTEGER"),
    ("users", "last_seen_at", "TIMESTAMP"),
    ("users", "username_lookup_failed_at", "TIMESTAMP"),
    ("users", "share_tip_sent_at", "TIMESTAMP"),
    ("users", "dm_save_count", "INTEGER"),
    ("reels", "dm_save_number", "INTEGER"),
    ("reels", "dm_failed_at", "TIMESTAMP"),
    ("reels", "slides", "JSON"),
    ("reels", "shared_media_id", "VARCHAR(20)"),
    ("reels", "music_tracks", "JSON"),
    ("reels", "music_fingerprints", "BYTEA" if engine.dialect.name == "postgresql" else "BLOB"),
    ("reels", "caption", "TEXT"),
    ("reels", "author_handle", "VARCHAR(100)"),
    ("reels", "saved_at", "TIMESTAMP"),
    ("transcripts", "translated_text", "TEXT"),
    ("transcripts", "translated_summary", "TEXT"),
]


def run_migrations():
    from sqlalchemy import inspect, text
    is_postgres = engine.dialect.name == "postgresql"
    with engine.begin() as conn:
        if is_postgres:
            # Serialize the two workers' CREATE TABLE checks. Deny Supabase's API
            # roles access to the credential table in the same transaction.
            conn.execute(text("SELECT pg_advisory_xact_lock(73353639)"))
        new_credentials = is_postgres and not inspect(conn).has_table("instagram_credentials")
        new_counts = is_postgres and not inspect(conn).has_table("product_counts")
        private_tables = [name for name in ("reel_personal", "tool_preferences", "saved_searches", "revisit_counts",
                                            "discover_members", "discover_listings", "discover_state", "collection_shares")
                          if is_postgres and not inspect(conn).has_table(name)]
        Base.metadata.create_all(bind=conn)
        from datetime import datetime
        conn.execute(text("INSERT INTO discover_state (id, started, revision) VALUES (1, :now, 0) "
                          "ON CONFLICT (id) DO NOTHING"), {"now": datetime.utcnow()})
        for name in private_tables:
            conn.execute(text(f"ALTER TABLE {name} ENABLE ROW LEVEL SECURITY"))
        if new_counts:
            conn.execute(text("ALTER TABLE product_counts ENABLE ROW LEVEL SECURITY"))
        if new_credentials:
            conn.execute(text("ALTER TABLE instagram_credentials ENABLE ROW LEVEL SECURITY"))
    inspector = inspect(engine)
    for table, column, col_type in _ADDED_COLUMNS:
        try:
            existing = {c["name"] for c in inspector.get_columns(table)}
            if column in existing:
                continue
            with engine.begin() as conn:
                # During a deploy the old instance still holds connections; never wait on its locks,
                # or startup hangs and the health check fails the deploy
                if is_postgres:
                    conn.execute(text("SET LOCAL lock_timeout = '5s'"))
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}"))
            print(f"[DB Migration] Added {table}.{column}")
        except Exception as e:
            # Two workers start together and race to add the same column: that's fine
            if "already exists" in str(e).lower() or "duplicate column" in str(e).lower():
                print(f"[DB Migration] {table}.{column} was added by another worker")
            else:
                print(f"[DB Migration] {table}.{column}: {e}")
