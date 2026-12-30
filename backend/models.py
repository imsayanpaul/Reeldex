import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, Float, Boolean, JSON, ForeignKey, LargeBinary
from sqlalchemy.orm import relationship, deferred, column_property
from backend.database import Base

class User(Base):
    """A ReelDex user: a web guest, or an account linked to Instagram."""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=True)
    display_name = Column(String(100), default="ReelDex Explorer")
    instagram_sender_id = Column(String(100), unique=True, index=True, nullable=True)
    instagram_username = Column(String(100), nullable=True)
    auth_token = Column(String(255), unique=True, index=True, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    last_seen_at = Column(DateTime, nullable=True)  # updated at most every 10 minutes
    username_lookup_failed_at = Column(DateTime, nullable=True)  # Instagram had no @username; retried weekly
    share_tip_sent_at = Column(DateTime, nullable=True)  # when they got the "send the post link" steps
    dm_save_count = Column(Integer, nullable=True)  # completed DM saves since tips launched

    # Relationships
    reels = relationship("ReelItem", back_populates="user", cascade="all, delete-orphan")
    pairing_codes = relationship("PairingCode", back_populates="user", cascade="all, delete-orphan")
    collections = relationship("Collection", back_populates="user", cascade="all, delete-orphan")


class Collection(Base):
    """User-created custom collection / folder (e.g. 'Startup Ideas', 'Fitness')."""
    __tablename__ = "collections"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String(100), nullable=False)
    emoji = Column(String(20), default="📁")
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="collections")
    reels = relationship("ReelItem", back_populates="collection")


class CollectionShare(Base):
    """One replaceable read-only link per collection, independent of account credentials."""
    __tablename__ = "collection_shares"
    collection_id = Column(Integer, ForeignKey("collections.id", ondelete="CASCADE"), primary_key=True)
    digest = Column(String(64), nullable=False, unique=True)
    selection = Column(JSON, nullable=False)


class PairingCode(Base):
    """Temporary 6-digit codes used to link Instagram accounts to web users."""
    __tablename__ = "pairing_codes"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(20), unique=True, index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    expires_at = Column(DateTime, nullable=False)
    is_used = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    user = relationship("User", back_populates="pairing_codes")


class ReelItem(Base):
    """Represents a processed Instagram reel in a user's vault."""
    __tablename__ = "reels"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    collection_id = Column(Integer, ForeignKey("collections.id"), nullable=True, index=True)
    reel_url = Column(String(500), nullable=False)
    shortcode = Column(String(100), index=True)
    title = Column(String(300), nullable=True)
    author = Column(String(100), nullable=True)
    author_handle = Column(String(100), nullable=True)  # null on legacy rows, empty if display name only
    thumbnail_url = Column(String(1000), nullable=True)
    duration = Column(Float, nullable=True)
    caption = Column(Text, nullable=True)  # the creator's Instagram caption
    
    slides = Column(JSON, nullable=True)  # ordered OCR results for image posts
    shared_media_id = Column(String(20), nullable=True)
    music_tracks = Column(JSON, nullable=True)  # populated only by an owner's explicit lookup
    # Keep the signatures out of vault queries and API responses.
    music_fingerprints = deferred(Column(LargeBinary, nullable=True))
    has_music_fingerprints = column_property(music_fingerprints.expression.is_not(None))

    # Metadata & Source
    source = Column(String(50), default="web_ui")  # "web_ui" or "instagram_dm"
    sender_id = Column(String(100), nullable=True)  # Instagram sender ID
    sender_username = Column(String(100), nullable=True)
    
    # AI Categorization & Insights
    category = Column(String(100), default="General", index=True)  # Tech & AI, Career & Jobs, Finance, etc.
    tags = Column(JSON, default=list)  # ["#remote-work", "#ai-agents"]
    action_items = Column(JSON, default=list)  # [{"type": "tool", "name": "Vicee"}, {"type": "code", "value": "SINGIN USA"}]

    # Processing Status
    status = Column(String(50), default="pending")  # pending, downloading, transcribing, completed, failed
    error_message = Column(Text, nullable=True)
    dm_replied = Column(Boolean, default=False)
    dm_save_number = Column(Integer, nullable=True)  # stable across retries and catch-up DMs
    # Retries reset created_at for processing timeouts. Retain the first save for the vault.
    saved_at = Column(DateTime, nullable=True)
    dm_failed_at = Column(DateTime, nullable=True)  # the reply couldn't be sent; caught up later
    
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="reels")
    collection = relationship("Collection", back_populates="reels")
    transcript = relationship("Transcript", back_populates="reel", uselist=False, cascade="all, delete-orphan")


class Transcript(Base):
    """Holds word-for-word transcript, timestamps, and AI summary."""
    __tablename__ = "transcripts"

    id = Column(Integer, primary_key=True, index=True)
    reel_id = Column(Integer, ForeignKey("reels.id"), unique=True, nullable=False)
    
    full_text = Column(Text, nullable=False)
    language = Column(String(20), default="en")
    summary = Column(Text, nullable=True)
    key_points = Column(JSON, default=list)
    segments = Column(JSON, default=list)  # [{"start": 0.0, "end": 2.5, "text": "..."}]
    translated_text = Column(Text, nullable=True)
    translated_summary = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    # Relationship
    reel = relationship("ReelItem", back_populates="transcript")


class SavedChat(Base):
    """An Ask Dex conversation the user chose to keep."""
    __tablename__ = "saved_chats"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    scope = Column(JSON, nullable=True)
    messages = Column(JSON, default=list)  # [{"role": "user"|"assistant", "content": str, "citations": [...]}]
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)


class InstagramCredential(Base):
    """One encrypted refresh chain per configured Instagram Login token."""
    __tablename__ = "instagram_credentials"

    seed_id = Column(String(64), primary_key=True)
    encrypted_token = Column(Text)
    refresh_at = Column(DateTime, nullable=False)
    expires_at = Column(DateTime)
    next_check = Column(DateTime, nullable=False)
    last_success = Column(DateTime)
    failed = Column(Boolean, nullable=False, default=False)


class BotSetting(Base):
    """Small shared values every worker must agree on, like Instagram's DM pause."""
    __tablename__ = "bot_settings"

    key = Column(String(64), primary_key=True)
    value = Column(String(64), nullable=True)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)


class WebhookEvent(Base):
    """Instagram message ids already handled. Shared by every worker, so a message Meta
    delivers twice (possibly to two workers at once) is only processed once."""
    __tablename__ = "webhook_events"

    mid = Column(String(255), primary_key=True)
    reel_id = Column(Integer)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, index=True)


class AIUsage(Base):
    """One AI call: who it was for, what it was for, and what it cost in tokens or audio seconds."""
    __tablename__ = "ai_usage"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    feature = Column(String(40), nullable=False, index=True)  # transcription, insights, ask-dex, translate
    model = Column(String(80), nullable=False)
    input_tokens = Column(Integer, default=0)
    output_tokens = Column(Integer, default=0)
    audio_seconds = Column(Float, default=0)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, index=True)


class Feedback(Base):
    """A message sent from the in-app feedback form."""
    __tablename__ = "feedback"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    category = Column(String(30), nullable=False, default="Other")
    rating = Column(Integer, nullable=True)  # 1-5, optional
    message = Column(Text, nullable=False)
    contact = Column(String(200), nullable=True)  # optional email or Instagram handle for a reply
    page = Column(String(40), nullable=True)  # which screen it was sent from
    created_at = Column(DateTime, default=datetime.datetime.utcnow, index=True)


class ReelPersonal(Base):
    """Account-owned annotations. Excluded from reel cache copies and AI prompts."""
    __tablename__ = "reel_personal"

    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    reel_id = Column(Integer, ForeignKey("reels.id", ondelete="CASCADE"), primary_key=True)
    favourite = Column(Boolean, nullable=False, default=False)
    note = Column(Text, nullable=False, default="")
    steps = Column(JSON, nullable=False, default=dict)
    opened_at = Column(DateTime)
    dismissed = Column(Boolean)
    snoozed_until = Column(DateTime)


class DiscoverMember(Base):
    __tablename__ = "discover_members"
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    since = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)


class DiscoverListing(Base):
    """Only moderator-authored public fields. No copies of private reel data."""
    __tablename__ = "discover_listings"
    code = Column(String(32), primary_key=True)
    author = Column(String(30))
    title = Column(String(120))
    category = Column(String(100))
    tools = Column(JSON, default=list)
    withdrawn = Column(Boolean, nullable=False, default=False)
    verified = Column(Boolean, nullable=False, default=False)
    checked_at = Column(DateTime)
    checking_until = Column(DateTime)


class DiscoverState(Base):
    """Shared cache invalidation across API workers, including historical months."""
    __tablename__ = "discover_state"
    id = Column(Integer, primary_key=True)
    started = Column(DateTime, nullable=False)
    revision = Column(Integer, nullable=False)


class RevisitCount(Base):
    """Repeat opens only, in UTC minute buckets for local calendar boundaries."""
    __tablename__ = "revisit_counts"

    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    reel_id = Column(Integer, ForeignKey("reels.id", ondelete="CASCADE"), primary_key=True)
    minute = Column(DateTime, primary_key=True)
    count = Column(Integer, nullable=False, default=1)


class SavedSearch(Base):
    __tablename__ = "saved_searches"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    query = Column(String(200), nullable=False)


class ToolPreference(Base):
    __tablename__ = "tool_preferences"

    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    tool_key = Column(String(200), primary_key=True)
    favourite = Column(Boolean, nullable=False, default=False)
    tried = Column(Boolean, nullable=False, default=False)


class ProductCount(Base):
    """Daily aggregate outcomes only. No user IDs, searches or message text."""
    __tablename__ = "product_counts"

    day = Column(String(10), primary_key=True)
    event = Column(String(24), primary_key=True)
    count = Column(Integer, nullable=False)


class ActivityDay(Base):
    """Seconds a user had ReelDex open and visible, per day (from a once-a-minute heartbeat)."""
    __tablename__ = "activity_days"

    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    day = Column(String(10), primary_key=True)  # YYYY-MM-DD (UTC)
    seconds = Column(Integer, nullable=False, default=0)
    last_beat_at = Column(DateTime, nullable=True)
