"""Declarative base and portable column helpers.

Only generic SQLAlchemy types are used so the schema runs unchanged on SQLite
and PostgreSQL. Datetimes are timezone-aware and always stored in UTC.
"""
import json
import zlib
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import DateTime, LargeBinary, MetaData
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.types import TypeDecorator

# Deterministic constraint names keep Alembic migrations portable across backends.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UTCDateTime(TypeDecorator):
    """DateTime(timezone=True) that always comes back timezone-aware (UTC).

    SQLite has no timezone storage: it keeps "2026-12-04 20:52:52.6" and returns a naive
    datetime. This used to subclass DateTime and override result_processor, but SQLAlchemy
    swaps the type for SQLite's own DATETIME when it compiles, so the override never ran and
    the API sent times without an offset (the browser then read UTC as local time). A
    TypeDecorator's hooks always run. The stored text is unchanged, so no data migration.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        # Store UTC wall time: SQLite would otherwise keep a non-UTC time's local digits.
        if isinstance(value, datetime) and value.tzinfo is not None:
            value = value.astimezone(timezone.utc)
        return value

    def process_result_value(self, value, dialect):
        if isinstance(value, datetime) and value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value


# ---------------------------------------------------------------- compressed JSON
# Test cases are ~85% of the database: generated "max"-size inputs are big JSON arrays.
# They are written once (by content sync) and read whole, never queried inside, so we
# store them as bytes: one tag byte, then either plain JSON (small values: zlib's header
# would make them bigger) or zlib-compressed JSON. Measured on the real data: 3.1x smaller.
_PLAIN, _ZLIB = b"j", b"z"
COMPRESS_MIN_BYTES = 64


def encode_json(value: Any) -> bytes:
    raw = json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode()
    if len(raw) < COMPRESS_MIN_BYTES:
        return _PLAIN + raw
    return _ZLIB + zlib.compress(raw, 6)


def decode_json(stored: Any) -> Any:
    """Also reads legacy rows written by the old JSON column type: SQLite gives those back
    as str, or as int/float, because a column declared JSON has NUMERIC affinity."""
    if isinstance(stored, (bytes, bytearray, memoryview)):
        data = bytes(stored)
        body = zlib.decompress(data[1:]) if data[:1] == _ZLIB else data[1:]
        return json.loads(body)
    if isinstance(stored, str):
        return json.loads(stored)
    return stored  # legacy int/float (or None)


class CompressedJSON(TypeDecorator):
    """A JSON column stored as (optionally zlib-compressed) bytes. Portable: plain BLOB/BYTEA."""

    impl = LargeBinary
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return encode_json(value)  # None is stored as JSON null, like the old JSON column

    def process_result_value(self, value, dialect):
        return None if value is None else decode_json(value)
