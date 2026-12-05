from logging.config import fileConfig

from alembic import context
from app.config import get_settings
from app.db import models  # noqa: F401  (registers tables on Base.metadata)
from app.db.base import Base
from app.db.session import make_engine

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _url() -> str:
    # An explicit -x url=... or config override wins; otherwise use app settings.
    return config.attributes.get("url") or get_settings().database_url


def run_migrations_offline() -> None:
    context.configure(
        url=_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        render_as_batch=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connection = config.attributes.get("connection")
    if connection is not None:
        _run(connection)
        return
    engine = make_engine(_url())
    try:
        with engine.connect() as conn:
            sqlite = conn.dialect.name == "sqlite"
            if sqlite:
                # Batch mode rebuilds a table to ALTER it on SQLite: copy, DROP the old table,
                # rename. With foreign_keys=ON that DROP is a DELETE that CASCADES into every child
                # table (tests, hints, progress, sessions...). Turn the checks off for the
                # migration (the pragma only works outside a transaction), then verify after.
                conn.exec_driver_sql("PRAGMA foreign_keys=OFF")
                conn.commit()
            _run(conn)
            if sqlite:
                broken = conn.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
                conn.exec_driver_sql("PRAGMA foreign_keys=ON")
                conn.commit()
                if broken:
                    raise RuntimeError(f"migration left {len(broken)} broken foreign keys, e.g. {broken[:3]}")
    finally:
        engine.dispose()


def _render_item(type_, obj, autogen_context):
    # Migrations store UTCDateTime as a plain portable DateTime(timezone=True);
    # the UTC re-attach is a read-time concern of the ORM type only.
    # Likewise CompressedJSON is plain bytes on disk; encoding is the ORM type's concern.
    from app.db.base import CompressedJSON, UTCDateTime

    if type_ == "type" and isinstance(obj, UTCDateTime):
        return "sa.DateTime(timezone=True)"
    if type_ == "type" and isinstance(obj, CompressedJSON):
        return "sa.LargeBinary()"
    return False


def _run(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        render_item=_render_item,
        render_as_batch=True,  # SQLite needs batch mode for ALTER TABLE
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
