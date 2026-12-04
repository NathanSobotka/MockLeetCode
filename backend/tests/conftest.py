import functools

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
