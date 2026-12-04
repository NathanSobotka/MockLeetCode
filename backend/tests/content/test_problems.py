"""Every problem file must validate: its reference solution passes all of its
own tests, agrees with the brute force, and is fast enough. Runs in local
sandbox mode so it works without Docker. Skip with: pytest -m "not content"."""
import pytest

from app.config import get_settings
from app.content.validator import load_concepts, problem_files, validate_file

pytestmark = pytest.mark.content

CONTENT = get_settings().content_dir
FILES = problem_files(CONTENT)
CONCEPTS = {c.slug for c in load_concepts(CONTENT).concepts}


@pytest.mark.parametrize("path", FILES, ids=[p.stem for p in FILES])
def test_problem_is_valid(path):
    rep = validate_file(path, CONCEPTS, mode="local")
    assert rep.ok, "\n".join(rep.errors)


def test_slugs_are_unique():
    import yaml

    slugs = [yaml.safe_load(p.read_text(encoding="utf-8"))["slug"] for p in FILES]
    assert len(slugs) == len(set(slugs))
