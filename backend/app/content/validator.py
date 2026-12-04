"""Validate problem files by actually running them in the sandbox.

Checks, in order (any error -> the problem is not loaded):
  1. YAML parses and matches ProblemSpec; slug matches filename; concepts exist
  2. starter code loads and defines the entry point
  3. reference solution passes every visible and hand-written hidden test
  4. generator (if any): extra hidden tests, expected = reference output
  5. brute_force (if any): agrees with the reference on many small random inputs
  6. speed: reference finishes "max"-size inputs within the time limit
     (a brute force that ALSO finishes is only a warning)
Generators and checkers are trusted author content and run on the host;
reference/brute-force/starter code run in the sandbox like user code.
"""
from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from app.content.schema import ConceptsFile, ProblemSpec
from app.sandbox.checker import NO_EXPECTED, judge, make_comparator
from app.sandbox.service import execute_sync
from app.sandbox.types import Limits, RunOutcome, RunRequest, Verdict

MIN_HIDDEN_HANDWRITTEN = 8
SPEED_INPUTS = 3
CROSS_CHECK_BATCH = 250  # inputs per sandbox run during cross-checking


@dataclass
class GeneratedTest:
    input: dict
    expected: Any


@dataclass
class ValidationReport:
    path: Path
    slug: str | None = None
    spec: ProblemSpec | None = None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    generated: list[GeneratedTest] = field(default_factory=list)
    content_hash: str = ""

    @property
    def ok(self) -> bool:
        return not self.errors and self.spec is not None


def load_concepts(content_dir: Path) -> ConceptsFile:
    data = yaml.safe_load((content_dir / "concepts.yaml").read_text(encoding="utf-8"))
    spec = ConceptsFile.model_validate(data)
    for c in spec.concepts:
        if c.lesson and not (content_dir / "lessons" / c.lesson).is_file():
            raise ValueError(f"concept {c.slug}: lesson file content/lessons/{c.lesson} not found")
    return spec


def problem_files(content_dir: Path) -> list[Path]:
    return sorted((content_dir / "problems").glob("*.yaml"))


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_structure_check(code: str, source: str) -> list[str]:
    """Trusted author code (host side): check(tree, source) on the PARSED program, never run.
    A program that doesn't parse is reported as one problem rather than an exception."""
    import ast

    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        return [f"code does not parse: {e.msg} (line {e.lineno})"]
    ns: dict = {"ast": ast}
    exec(code, ns)  # noqa: S102  (trusted content, same rule as generators/checkers)
    return [str(x) for x in ns["check"](tree, source)]


def _seed(slug: str, salt: str) -> int:
    return int.from_bytes(hashlib.sha256(f"{slug}:{salt}".encode()).digest()[:8], "big")


def _load_generator(code: str):
    ns: dict = {}
    exec(compile(code, "<generator>", "exec"), ns)  # trusted content
    gen = ns.get("generate")
    if not callable(gen):
        raise ValueError("generator must define generate(rng, size)")
    return gen


def _run(spec: ProblemSpec, code: str, inputs: list[dict], per_test_ms: int | None = None,
         mode: str | None = None) -> RunOutcome:
    limits = Limits(per_test_ms=per_test_ms or spec.time_limit_ms)
    req = RunRequest(
        language=spec.language,
        code=code,
        kind=spec.kind,
        entry=spec.entry,
        signature=spec.signature_dict(),
        inputs=inputs,
        limits=limits,
    )
    return execute_sync(req, mode=mode)


def _describe_failure(j) -> str:
    f = j.first_failure
    if f is None:
        return j.message or j.verdict.value
    parts = [f"{j.verdict.value} on case {f.index}: input={_short(f.input)}"]
    if j.verdict == Verdict.WRONG_ANSWER:
        parts.append(f"expected={_short(f.expected)} got={_short(f.actual)}")
    if f.error:
        parts.append(f"error={f.error.strip()[-300:]}")
    return " ".join(parts)


def _short(v: Any, n: int = 200) -> str:
    s = repr(v)
    return s if len(s) <= n else s[:n] + "..."


def validate_file(path: Path, concept_slugs: set[str], mode: str | None = None,
                  require_hidden: bool = True) -> ValidationReport:
    rep = ValidationReport(path=path, content_hash=file_hash(path))

    # 1. schema -----------------------------------------------------------
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        spec = ProblemSpec.model_validate(data)
    except (yaml.YAMLError, ValidationError, ValueError) as exc:
        rep.errors.append(f"schema: {exc}")
        return rep
    rep.slug = spec.slug
    stem_slug = path.stem.split("-", 1)[1] if path.stem[:1].isdigit() and "-" in path.stem else path.stem
    if stem_slug != spec.slug:
        rep.errors.append(f"filename slug '{stem_slug}' != slug '{spec.slug}'")
    unknown = [c for c in spec.concepts if c not in concept_slugs]
    if unknown:
        rep.errors.append(f"unknown concepts: {unknown}")
    if require_hidden and len(spec.tests.hidden) < MIN_HIDDEN_HANDWRITTEN:
        rep.errors.append(
            f"needs at least {MIN_HIDDEN_HANDWRITTEN} hand-written hidden tests (has {len(spec.tests.hidden)})"
        )
    if spec.brute_force and not spec.generator:
        rep.warnings.append("brute_force given without generator: cross-check skipped")
    if rep.errors:
        return rep

    comparator = spec.comparator_spec()
    try:
        make_comparator(comparator)
    except Exception as exc:  # noqa: BLE001
        rep.errors.append(f"comparator: {exc}")
        return rep

    # 2. starter code loads -------------------------------------------------
    first_input = spec.tests.visible[0].input
    out = _run(spec, spec.starter_code[spec.language], [first_input], mode=mode)
    if out.internal_error:
        rep.errors.append(f"sandbox: {out.internal_error}")
        return rep
    if out.load_error:
        rep.errors.append(f"starter code does not load: {out.load_error.strip()[-300:]}")

    # 3. reference passes all hand-written tests -----------------------------
    ref = spec.reference_solution[spec.language]
    examples = [{"input": e.input, "expected": e.output} for e in spec.examples]
    handwritten = examples + [t.model_dump() for t in spec.tests.visible + spec.tests.hidden]
    inputs = [t["input"] for t in handwritten]
    expected = [t["expected"] for t in handwritten]
    out = _run(spec, ref, inputs, mode=mode)
    j = judge(out, inputs, expected, comparator, spec.time_limit_ms)
    if j.verdict != Verdict.PASSED:
        rep.errors.append(f"reference fails its own tests: {_describe_failure(j)}")
        rep.spec = spec
        return rep

    # 3b. mode-specific promises about the starter code ----------------------
    starter = spec.starter_code[spec.language]
    if spec.mode in ("debug", "refactor"):
        out = _run(spec, starter, inputs, mode=mode)
        sj = judge(out, inputs, expected, comparator, spec.time_limit_ms)
        if spec.mode == "debug" and sj.verdict == Verdict.PASSED:
            rep.errors.append("debug: the buggy starter code passes every test, so the bug is never caught")
        if spec.mode == "refactor" and sj.verdict != Verdict.PASSED:
            rep.errors.append(f"refactor: the starter code must already work, but {_describe_failure(sj)}")
    if spec.structure_check:
        try:
            ref_problems = run_structure_check(spec.structure_check, ref)
            starter_problems = run_structure_check(spec.structure_check, starter)
        except Exception as exc:  # noqa: BLE001
            rep.errors.append(f"structure_check: {exc}")
        else:
            if ref_problems:
                rep.errors.append(f"structure_check rejects the reference: {ref_problems}")
            if not starter_problems:
                rep.warnings.append("structure_check finds nothing to fix in the starter code")
    if rep.errors:
        rep.spec = spec
        return rep

    # 4-6. generator-driven checks ------------------------------------------
    if spec.generator:
        try:
            gen = _load_generator(spec.generator)
        except Exception as exc:  # noqa: BLE001
            rep.errors.append(f"generator: {exc}")
            rep.spec = spec
            return rep

        def make_inputs(size: str, count: int, salt: str) -> list[dict]:
            rng = random.Random(_seed(spec.slug, salt))
            return [gen(rng, size) for _ in range(count)]

        try:
            large = make_inputs("large", spec.generated_tests, "large")
            small = make_inputs("small", spec.cross_check_trials, "small") if spec.brute_force else []
            biggest = make_inputs("max", SPEED_INPUTS, "max")
        except Exception as exc:  # noqa: BLE001
            rep.errors.append(f"generator raised: {exc!r}")
            rep.spec = spec
            return rep

        # 4. generated hidden tests
        out = _run(spec, ref, large, mode=mode)
        j = judge(out, large, [NO_EXPECTED] * len(large), comparator, spec.time_limit_ms)
        if j.verdict != Verdict.PASSED:
            rep.errors.append(f"reference fails on generated input: {_describe_failure(j)}")
        else:
            rep.generated = [GeneratedTest(c.input, c.actual) for c in j.cases]

        # 5. cross-check against brute force
        if spec.brute_force and not rep.errors:
            brute = spec.brute_force[spec.language]
            for start in range(0, len(small), CROSS_CHECK_BATCH):
                batch = small[start : start + CROSS_CHECK_BATCH]
                ref_out = _run(spec, ref, batch, per_test_ms=10_000, mode=mode)
                rj = judge(ref_out, batch, [NO_EXPECTED] * len(batch), comparator, 10_000)
                if rj.verdict != Verdict.PASSED:
                    rep.errors.append(f"reference fails on small input: {_describe_failure(rj)}")
                    break
                truth = [c.actual for c in rj.cases]
                b_out = _run(spec, brute, batch, per_test_ms=10_000, mode=mode)
                bj = judge(b_out, batch, truth, comparator, 10_000)
                if bj.verdict != Verdict.PASSED:
                    f = bj.first_failure
                    if bj.verdict == Verdict.WRONG_ANSWER and f is not None:
                        rep.errors.append(
                            "reference and brute force disagree: "
                            f"input={_short(f.input)} reference={_short(f.expected)} brute={_short(f.actual)}"
                        )
                    else:
                        rep.errors.append(f"brute force failed: {_describe_failure(bj)}")
                    break

        # 6. speed check
        if not rep.errors:
            out = _run(spec, ref, biggest, mode=mode)
            j = judge(out, biggest, [NO_EXPECTED] * len(biggest), comparator, spec.time_limit_ms)
            if j.verdict != Verdict.PASSED:
                rep.errors.append(f"reference too slow or failing at max size: {_describe_failure(j)}")
            elif spec.brute_force:
                b_out = _run(spec, spec.brute_force[spec.language], biggest[:1], mode=mode)
                bj = judge(b_out, biggest[:1], [NO_EXPECTED], comparator, spec.time_limit_ms)
                if bj.verdict == Verdict.PASSED:
                    rep.warnings.append(
                        "brute force also finishes the max-size input in time; "
                        "the time limit may not separate good and naive solutions"
                    )
    else:
        rep.warnings.append("no generator: only hand-written tests are used")

    rep.spec = spec
    return rep


def validate_all(content_dir: Path, mode: str | None = None, only: str | None = None,
                 require_hidden: bool = True) -> list[ValidationReport]:
    concepts = load_concepts(content_dir)
    slugs = {c.slug for c in concepts.concepts}
    reports = []
    seen: dict[str, Path] = {}
    for path in problem_files(content_dir):
        if only and only not in path.stem:
            continue
        rep = validate_file(path, slugs, mode=mode, require_hidden=require_hidden)
        if rep.slug:
            if rep.slug in seen:
                rep.errors.append(f"duplicate slug also used by {seen[rep.slug].name}")
            seen[rep.slug] = path
        reports.append(rep)
    return reports
