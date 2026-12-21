"""Isolated SQLAlchemy Core metadata for RomM Arena tables.

All Arena tables live outside RomM's ORM Base.metadata and Alembic revision
chain so upstream migrations can be merged or rebased without conflicts.
"""

from threading import Lock

from sqlalchemy import (
    Column,
    DateTime,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    Text,
)

from handler.database.base_handler import sync_engine
from logger.logger import log

arena_metadata = MetaData()

arena_settings_table = Table(
    "arena_settings",
    arena_metadata,
    Column("key", String(64), primary_key=True),
    Column("value", Text, nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
)

arena_play_minutes_table = Table(
    "arena_play_minutes",
    arena_metadata,
    Column("bucket_date", String(10), primary_key=True),
    Column("username", String(100), primary_key=True),
    Column("rom_id", Integer, primary_key=True),
    Column("rom_name", String(255), nullable=False),
    Column("platform_slug", String(64), nullable=False),
    Column("platform_name", String(128), nullable=False),
    Column("minutes", Integer, nullable=False, default=0),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Index("idx_arena_play_minutes_date", "bucket_date"),
    Index("idx_arena_play_minutes_user", "username"),
)

_tables_ready = False
_tables_lock = Lock()


def ensure_arena_tables() -> None:
    """Create RomM Arena tables if they do not exist yet."""
    global _tables_ready
    if _tables_ready:
        return
    with _tables_lock:
        if _tables_ready:
            return
        arena_metadata.create_all(bind=sync_engine, checkfirst=True)
        _tables_ready = True
        log.info("RomM Arena database tables verified")
