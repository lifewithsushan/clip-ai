import datetime
from sqlalchemy import Column, Integer, Float, String, Text, DateTime, ForeignKey, JSON, Boolean
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


DEFAULT_PREFS = {
    "font_family": "Arial",
    "font_size": 18,
    "font_color": "#FFFFFF",
    "outline_color": "#000000",
    "outline_width": 2,
    "caption_position": "bottom",
    "watermark_text": "",
    "language": "en",
    "quality": "720p",
    "ollama_model": "llama3.2:latest",
    "background_music": False,
    "music_url": "",
    "music_volume": 0.15,
    "remove_silence": False,
    "active_template": None,
    "num_moments": 3,
    "export_formats": ["landscape", "vertical"],
    "enable_gif": False,
}


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    email = Column(String(255), unique=True, nullable=False)
    display_name = Column(String(255), default="")
    hashed_password = Column(String(255), nullable=False)
    api_key = Column(String(64), unique=True, index=True, nullable=True)
    is_active = Column(Integer, default=1)
    is_pro = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    preferences = Column(JSON, default=None)
    templates = Column(JSON, default=None)
    google_token = Column(JSON, default=None)
    tiktok_token = Column(JSON, default=None)
    instagram_token = Column(JSON, default=None)
    daily_usage = Column(Integer, default=0)
    daily_usage_date = Column(String(10), nullable=True)
    webhook_url = Column(String(512), nullable=True)
    email_notifications = Column(Integer, default=0)
    stripe_customer_id = Column(String(255), nullable=True)
    stripe_subscription_id = Column(String(255), nullable=True)
    stripe_subscription_status = Column(String(64), nullable=True)

    pipelines = relationship("Pipeline", back_populates="user")

    def get_prefs(self) -> dict:
        prefs = self.preferences or {}
        return {**DEFAULT_PREFS, **prefs}


class Pipeline(Base):
    __tablename__ = "pipelines"

    id = Column(Integer, primary_key=True)
    video_id = Column(String(32), unique=True, nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    url = Column(Text, nullable=False)
    status = Column(String(32), default="queued")
    progress = Column(Integer, default=0)
    error = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)
    title = Column(Text, nullable=True)
    hashtags = Column(Text, nullable=True)
    transcript_override = Column(JSON, nullable=True)
    is_batch = Column(Integer, default=0)
    batch_group = Column(String(32), nullable=True)
    source_type = Column(String(16), default="youtube")
    source_filename = Column(String(255), nullable=True)

    user = relationship("User", back_populates="pipelines")
    clips = relationship("Clip", back_populates="pipeline", cascade="all, delete-orphan")


class Clip(Base):
    __tablename__ = "clips"

    id = Column(Integer, primary_key=True)
    pipeline_id = Column(Integer, ForeignKey("pipelines.id"), nullable=False)
    index = Column(Integer, nullable=False)
    start = Column(Float, nullable=False)
    end = Column(Float, nullable=False)
    reason = Column(String(255), default="")
    name = Column(String(255), default="")
    landscape_path = Column(String(512), nullable=True)
    vertical_path = Column(String(512), nullable=True)
    square_path = Column(String(512), nullable=True)
    gif_path = Column(String(512), nullable=True)
    share_code = Column(String(32), unique=True, nullable=True)

    pipeline = relationship("Pipeline", back_populates="clips")


class AnalyticsEvent(Base):
    __tablename__ = "analytics_events"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    event = Column(String(64), nullable=False)
    video_id = Column(String(32), nullable=True)
    metadata_ = Column("metadata", JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
