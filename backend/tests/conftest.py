import functools

from sqlalchemy import event

import pytest

from app.config import get_settings


@functools.cache
def _docker_ready() -> tuple[bool, str]:
    from app.sandbox.runners.docker import docker_available, image_exists

    if not docker_available():
        return False, "Docker is not installed or not running"
    image = get_settings().docker_image_python
    if not image_exists(image):
        return False, (
            f"runner image {image} not built: "
            "docker build -f docker/python.Dockerfile -t mocklc-runner-python:3.12 ."
        )
    return True, ""


def sandbox_modes() -> list:
    """Parametrize values for tests that must hold in both sandbox modes."""
    ok, reason = _docker_ready()
    return [
        pytest.param("local", id="local"),
        pytest.param(
            "docker",
            id="docker",
            marks=[pytest.mark.docker, pytest.mark.skipif(not ok, reason=reason)],
        ),
    ]


@pytest.fixture
def docker_required():
    ok, reason = _docker_ready()
    if not ok:
        pytest.skip(reason)


class QueryCounter:
    """Counts SQL statements sent to the database while active (a regression guard for N+1 loops)."""

    def __init__(self, db):
        self.engine, self.n = db.get_bind(), 0

    def _count(self, *_):
        self.n += 1

    def __enter__(self):
        event.listen(self.engine, "before_cursor_execute", self._count)
        return self

    def __exit__(self, *_):
        event.remove(self.engine, "before_cursor_execute", self._count)
