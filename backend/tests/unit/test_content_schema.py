import copy

import pytest
import yaml
from pydantic import ValidationError

from app.config import get_settings
from app.content.schema import ConceptsFile, ProblemSpec

TEMPLATE = get_settings().content_dir / "problems" / "0004-pair-to-target.yaml"


@pytest.fixture
def data():
    return yaml.safe_load(TEMPLATE.read_text(encoding="utf-8"))


def test_template_parses(data):
    spec = ProblemSpec.model_validate(data)
    assert spec.entry == "find_pair"
    assert spec.comparator_spec()["type"] == "checker"


def test_hints_need_all_four_levels(data):
    d = copy.deepcopy(data)
    del d["hints"][4]
    with pytest.raises(ValidationError):
        ProblemSpec.model_validate(d)


def test_test_inputs_must_match_params(data):
    d = copy.deepcopy(data)
    d["tests"]["hidden"][0]["input"] = {"amounts": []}
    with pytest.raises(ValidationError, match="don't match params"):
        ProblemSpec.model_validate(d)


def test_classic_needs_leetcode_ref(data):
    d = copy.deepcopy(data)
    d["source"] = "classic"
    with pytest.raises(ValidationError, match="leetcode"):
        ProblemSpec.model_validate(d)


def test_unknown_fields_rejected(data):
    d = copy.deepcopy(data)
    d["sneaky"] = 1
    with pytest.raises(ValidationError):
        ProblemSpec.model_validate(d)


def test_bad_type_rejected(data):
    d = copy.deepcopy(data)
    d["signature"]["params"][0]["type"] = "numpy.ndarray"
    with pytest.raises(ValidationError):
        ProblemSpec.model_validate(d)


def test_concepts_file_is_valid():
    path = get_settings().content_dir / "concepts.yaml"
    spec = ConceptsFile.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    slugs = {c.slug for c in spec.concepts}
    required = {
        "arrays", "strings", "hash-maps", "two-pointers", "sliding-window", "stacks", "queues",
        "linked-lists", "binary-search", "trees", "heaps", "graphs", "backtracking", "greedy",
        "intervals", "dynamic-programming",
    }
    assert required <= slugs


def test_prereq_must_come_earlier():
    with pytest.raises(ValidationError, match="earlier"):
        ConceptsFile.model_validate(
            {"concepts": [
                {"slug": "a", "name": "A", "tier": "core", "order": 1, "prereqs": ["b"]},
                {"slug": "b", "name": "B", "tier": "core", "order": 2},
            ]}
        )
