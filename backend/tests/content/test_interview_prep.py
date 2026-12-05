"""content/interview_prep.yaml: every entry is a real, solvable problem, listed once."""
import pytest
import yaml

from app.config import get_settings
from app.content.interview_prep import PrepFile, load_prep
from app.content.validator import problem_files

CONTENT = get_settings().content_dir


def test_every_entry_is_an_existing_solve_problem():
    prep = load_prep(CONTENT)
    problems = {}
    for path in problem_files(CONTENT):
        d = yaml.safe_load(path.read_text(encoding="utf-8"))
        problems[d["slug"]] = d
    for e in prep.problems:
        assert e.slug in problems, f"{e.slug}: no such problem"
        # Interview Prep is for writing solutions, not the debug/refactor/SQL tracks.
        assert problems[e.slug].get("mode", "solve") == "solve", e.slug
    assert len(prep.problems) >= 100


def test_unknown_company_and_duplicates_are_rejected():
    with pytest.raises(ValueError, match="not listed"):
        PrepFile.model_validate({"companies": {"google": "Google"},
                                 "problems": [{"slug": "a", "companies": ["nasa"]}]})
    with pytest.raises(ValueError, match="listed twice"):
        PrepFile.model_validate({"companies": {"google": "Google"},
                                 "problems": [{"slug": "a", "companies": ["google"]}] * 2})
