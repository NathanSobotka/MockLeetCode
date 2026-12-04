"""Language registry. Adding C# or C means adding a LanguageSpec here, plus a
runner image (docker/<lang>.Dockerfile) and a harness that speaks the same
JSON protocol as languages/python/harness.py."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

LANG_DIR = Path(__file__).resolve().parent


@dataclass(frozen=True)
class LanguageSpec:
    key: str
    display_name: str
    monaco_id: str
    harness_path: Path
    docker_command: list[str]
    docker_image: str | None = None  # None -> settings.docker_image_<key>
    # Local mode command; "{python}" is replaced with the host interpreter.
    local_command: list[str] | None = None
    file_extension: str = ""
    extra: dict = field(default_factory=dict)


_PY_HARNESS = LANG_DIR / "python" / "harness.py"

LANGUAGES: dict[str, LanguageSpec] = {
    "python": LanguageSpec(
        key="python",
        display_name="Python 3",
        monaco_id="python",
        harness_path=_PY_HARNESS,
        docker_command=["python", "-I", "/sandbox/harness.py"],
        local_command=["{python}", "-I", str(_PY_HARNESS)],
        file_extension=".py",
    ),
}


def get_language(key: str) -> LanguageSpec:
    try:
        return LANGUAGES[key]
    except KeyError:
        raise ValueError(f"Unsupported language: {key}") from None
