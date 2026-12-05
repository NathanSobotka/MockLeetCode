"""Full schema (see plan section 2). Single-user app: no user_id columns."""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CompressedJSON, UTCDateTime, utcnow


def _in(col: str, values: tuple[str, ...]) -> str:
    quoted = ", ".join(f"'{v}'" for v in values)
    return f"{col} IN ({quoted})"


DIFFICULTIES = ("easy", "medium", "hard")
SOURCES = ("original", "classic")
TIERS = ("foundation", "core", "advanced")
VISIBILITIES = ("visible", "hidden")
PROGRESS_STATUSES = ("attempted", "solved", "mastered")
SESSION_STATUSES = ("in_progress", "solved", "gave_up", "abandoned")
SUBMIT_MODES = ("run", "submit")
PROBLEM_KINDS = ("function", "class", "sql")  # sql = Databases track (a query, run in SQLite)
VERDICTS = (
    "passed",
    "wrong_answer",
    "runtime_error",
    "time_limit_exceeded",
    "memory_limit_exceeded",
    "internal_error",
)
ITEM_TYPES = ("problem", "lld")
REVIEW_REASONS = ("scheduled", "variant")
REVIEW_STATUSES = ("active", "mastered", "retired")
THREAD_KINDS = ("help", "tutor", "walk")
LLD_STAGES = ("clarify", "classes", "relationships", "patterns", "new_requirement", "done")


# ---------------------------------------------------------------- content


class Concept(Base):
    __tablename__ = "concepts"
    __table_args__ = (CheckConstraint(_in("tier", TIERS), name="tier"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(128))
    roadmap_order: Mapped[int] = mapped_column(Integer)
    tier: Mapped[str] = mapped_column(String(16))
    description: Mapped[str] = mapped_column(Text, default="")
    # Phases 9-11: practice track and the lesson shown on the Learn page.
    track: Mapped[str] = mapped_column(String(16), default="algorithms", server_default="algorithms", index=True)
    lesson_md: Mapped[str] = mapped_column(Text, default="", server_default="")


class ConceptPrereq(Base):
    __tablename__ = "concept_prereqs"

    concept_id: Mapped[int] = mapped_column(ForeignKey("concepts.id", ondelete="CASCADE"), primary_key=True)
    prereq_concept_id: Mapped[int] = mapped_column(
        ForeignKey("concepts.id", ondelete="CASCADE"), primary_key=True
    )


class Problem(Base):
    __tablename__ = "problems"
    __table_args__ = (
        CheckConstraint(_in("difficulty", DIFFICULTIES), name="difficulty"),
        CheckConstraint(_in("source", SOURCES), name="source"),
        CheckConstraint(_in("kind", PROBLEM_KINDS), name="kind"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(128), unique=True)
    # The NNNN from the content file name (0015-next-taller-building.yaml -> 15): the
    # problem's public number. Not the primary key, whose order depends on sync history.
    number: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(256))
    difficulty: Mapped[str] = mapped_column(String(8), index=True)
    kind: Mapped[str] = mapped_column(String(16), default="function")
    source: Mapped[str] = mapped_column(String(16), default="original")
    leetcode_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    leetcode_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    lists: Mapped[list] = mapped_column(JSON, default=list)
    description_md: Mapped[str] = mapped_column(Text)
    constraints_md: Mapped[str] = mapped_column(Text, default="")
    examples: Mapped[list] = mapped_column(JSON, default=list)
    signature: Mapped[dict] = mapped_column(JSON)
    starter_code: Mapped[dict] = mapped_column(JSON)
    comparator: Mapped[dict] = mapped_column(JSON)
    expected_time: Mapped[str] = mapped_column(String(64))
    expected_space: Mapped[str] = mapped_column(String(64))
    time_limit_ms: Mapped[int] = mapped_column(Integer, default=2000)
    # Phases 9-11: solve | debug | refactor | pattern, and that mode's extra content
    # ({bug}, {refactor_goals}, {pattern, structure_check}). mode_data is never sent whole to
    # the browser: the bug location would give the answer away.
    mode: Mapped[str] = mapped_column(String(16), default="solve", server_default="solve", index=True)
    mode_data: Mapped[dict] = mapped_column(JSON, default=dict, server_default="{}")
    content_hash: Mapped[str] = mapped_column(String(64))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, onupdate=utcnow)

    concepts: Mapped[list[ProblemConcept]] = relationship(
        back_populates="problem", cascade="all, delete-orphan"
    )
    # lazy="raise": a problem's generated hidden tests can be ~1 MB, so code must query
    # exactly the rows it needs (see app/services/testcases.py) instead of loading them all.
    # passive_deletes: the database's ON DELETE CASCADE removes them; the ORM needn't load them.
    test_cases: Mapped[list[TestCase]] = relationship(
        back_populates="problem", cascade="all, delete-orphan", order_by="TestCase.ordinal",
        lazy="raise", passive_deletes=True,
    )


class ProblemConcept(Base):
    __tablename__ = "problem_concepts"
    __table_args__ = (Index("ix_problem_concepts_concept", "concept_id", "is_primary"),)

    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id", ondelete="CASCADE"), primary_key=True)
    concept_id: Mapped[int] = mapped_column(ForeignKey("concepts.id", ondelete="CASCADE"), primary_key=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False)

    problem: Mapped[Problem] = relationship(back_populates="concepts")
    concept: Mapped[Concept] = relationship()


class TestCase(Base):
    __tablename__ = "test_cases"
    __table_args__ = (
        CheckConstraint(_in("visibility", VISIBILITIES), name="visibility"),
        # Serves "visible tests of problem P, in order" and "count hidden tests of P".
        Index("ix_test_cases_problem_vis", "problem_id", "visibility", "ordinal"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id", ondelete="CASCADE"))
    visibility: Mapped[str] = mapped_column(String(8))
    ordinal: Mapped[int] = mapped_column(Integer)
    input: Mapped[dict] = mapped_column(CompressedJSON)
    expected: Mapped[object] = mapped_column(CompressedJSON)

    problem: Mapped[Problem] = relationship(back_populates="test_cases")


class ReferenceSolution(Base):
    """Never returned by any API route."""

    __tablename__ = "reference_solutions"

    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id", ondelete="CASCADE"), primary_key=True)
    language: Mapped[str] = mapped_column(String(16), primary_key=True)
    code: Mapped[str] = mapped_column(Text)


class Hint(Base):
    __tablename__ = "hints"
    __table_args__ = (CheckConstraint("level BETWEEN 1 AND 4", name="level"),)

    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id", ondelete="CASCADE"), primary_key=True)
    level: Mapped[int] = mapped_column(Integer, primary_key=True)
    content_md: Mapped[str] = mapped_column(Text)


class LldQuestion(Base):
    __tablename__ = "lld_questions"
    __table_args__ = (CheckConstraint(_in("difficulty", DIFFICULTIES), name="difficulty"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(128), unique=True)
    title: Mapped[str] = mapped_column(String(256))
    difficulty: Mapped[str] = mapped_column(String(8))
    prompt_md: Mapped[str] = mapped_column(Text)
    stages: Mapped[dict] = mapped_column(JSON)
    rubric: Mapped[dict] = mapped_column(JSON)
    hints: Mapped[dict] = mapped_column(JSON, default=dict)
    new_requirement_md: Mapped[str] = mapped_column(Text)
    reference_design_md: Mapped[str] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(String(64))


# ---------------------------------------------------------------- activity


class Settings(Base):
    __tablename__ = "settings"

    id: Mapped[int] = mapped_column(primary_key=True, default=1)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC")
    preferred_language: Mapped[str] = mapped_column(String(16), default="python")
    daily_goal: Mapped[int] = mapped_column(Integer, default=2)
    # AI choice from the Settings page (Phase 8). NULL = use LLM_PROVIDER / LLM_MODEL from .env.
    # API keys are deliberately NOT stored here: they stay in .env.
    llm_provider: Mapped[str | None] = mapped_column(String(32), nullable=True)
    llm_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class ProblemProgress(Base):
    __tablename__ = "problem_progress"
    __table_args__ = (CheckConstraint(_in("status", PROGRESS_STATUSES), name="status"),)

    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id", ondelete="CASCADE"), primary_key=True)
    status: Mapped[str] = mapped_column(String(16), default="attempted", index=True)
    first_opened_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    first_solved_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    last_attempt_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    attempts_count: Mapped[int] = mapped_column(Integer, default=0)
    solve_count: Mapped[int] = mapped_column(Integer, default=0)
    best_runtime_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    # The latest code in the editor: autosaved while typing (PUT /problems/{slug}/code) and on
    # every Run/Submit. code_saved_at lets the editor tell it apart from an older browser draft.
    last_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    code_saved_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    starred: Mapped[bool] = mapped_column(Boolean, default=False)
    notes_md: Mapped[str] = mapped_column(Text, default="")


class WorkSession(Base):
    __tablename__ = "work_sessions"
    __table_args__ = (
        CheckConstraint(_in("status", SESSION_STATUSES), name="status"),
        CheckConstraint("max_help_level BETWEEN 0 AND 5", name="help_level"),
        CheckConstraint("confidence IS NULL OR confidence BETWEEN 0 AND 2", name="confidence"),
        # "the open session for problem P" and "latest sessions of P" (replaces the problem_id index).
        Index("ix_work_sessions_problem_status", "problem_id", "status", "started_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id", ondelete="CASCADE"))
    started_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, index=True)
    ended_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True, index=True)
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    active_seconds: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(16), default="in_progress", index=True)
    max_help_level: Mapped[int] = mapped_column(Integer, default=0)
    failed_submissions: Mapped[int] = mapped_column(Integer, default=0)
    # Optional timer: NULL = untimed (no clock, no overtime points); otherwise the
    # active_seconds value when the timer was switched on (0 = timed from the start).
    # (No column default: SQLAlchemy would swap an explicit None for it.)
    timer_from_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    confidence: Mapped[int | None] = mapped_column(Integer, nullable=True)
    struggle_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    review_item_id: Mapped[int | None] = mapped_column(
        ForeignKey("review_items.id", ondelete="SET NULL"), nullable=True
    )


class Submission(Base):
    __tablename__ = "submissions"
    __table_args__ = (
        CheckConstraint(_in("mode", SUBMIT_MODES), name="mode"),
        CheckConstraint(_in("verdict", VERDICTS), name="verdict"),
        # Composite indexes replace the single-column ones on their first column.
        Index("ix_submissions_problem_created", "problem_id", "created_at"),  # attempts list
        Index("ix_submissions_session_mode", "session_id", "mode", "verdict"),  # failed submits per session
        Index("ix_submissions_mode_verdict", "mode", "verdict"),  # acceptance rate
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int | None] = mapped_column(
        ForeignKey("work_sessions.id", ondelete="SET NULL"), nullable=True
    )
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id", ondelete="CASCADE"))
    language: Mapped[str] = mapped_column(String(16))
    code: Mapped[str] = mapped_column(Text)
    mode: Mapped[str] = mapped_column(String(8))
    verdict: Mapped[str] = mapped_column(String(32))
    passed: Mapped[int] = mapped_column(Integer, default=0)
    total: Mapped[int] = mapped_column(Integer, default=0)
    runtime_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    failing_case: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    # Debug / refactor / pattern problems: the quality report from services/practice.py
    # (lines changed, metrics before/after, structure issues; plus the AI rubric later).
    quality: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    results: Mapped[list | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, index=True)


class HelpThread(Base):
    __tablename__ = "help_threads"
    __table_args__ = (
        # help: Need Help level 0-5; walk: walkthrough step (1-based, total+1 = finished)
        CheckConstraint("current_level BETWEEN 0 AND 10", name="level"),
        CheckConstraint(
            "(session_id IS NOT NULL) OR (lld_session_id IS NOT NULL)", name="has_owner"
        ),
        CheckConstraint(_in("kind", THREAD_KINDS), name="kind"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # help = level-gated Need Help; tutor = free chat that is never given hints or the solution;
    # walk = structured walkthrough, only after giving up
    kind: Mapped[str] = mapped_column(String(8), default="help", server_default="help")
    session_id: Mapped[int | None] = mapped_column(
        ForeignKey("work_sessions.id", ondelete="CASCADE"), nullable=True, index=True
    )
    lld_session_id: Mapped[int | None] = mapped_column(
        ForeignKey("lld_sessions.id", ondelete="CASCADE"), nullable=True, index=True
    )
    current_level: Mapped[int] = mapped_column(Integer, default=0)
    level5_confirmed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class HelpMessage(Base):
    __tablename__ = "help_messages"
    __table_args__ = (CheckConstraint(_in("role", ("user", "assistant")), name="role"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    thread_id: Mapped[int] = mapped_column(ForeignKey("help_threads.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(16))
    level: Mapped[int] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class CodeReview(Base):
    __tablename__ = "code_reviews"

    id: Mapped[int] = mapped_column(primary_key=True)
    submission_id: Mapped[int] = mapped_column(
        ForeignKey("submissions.id", ondelete="CASCADE"), unique=True
    )
    model: Mapped[str] = mapped_column(String(64))
    review: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class LldSession(Base):
    __tablename__ = "lld_sessions"
    __table_args__ = (
        CheckConstraint(_in("current_stage", LLD_STAGES), name="stage"),
        CheckConstraint(_in("status", SESSION_STATUSES), name="status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("lld_questions.id", ondelete="CASCADE"), index=True)
    current_stage: Mapped[str] = mapped_column(String(32), default="clarify")
    status: Mapped[str] = mapped_column(String(16), default="in_progress", index=True)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    ended_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    active_seconds: Mapped[int] = mapped_column(Integer, default=0)
    max_help_level: Mapped[int] = mapped_column(Integer, default=0)
    confidence: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rubric_scores: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    rubric_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    struggle_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    review_item_id: Mapped[int | None] = mapped_column(
        ForeignKey("review_items.id", ondelete="SET NULL"), nullable=True
    )


class LldMessage(Base):
    __tablename__ = "lld_messages"
    __table_args__ = (CheckConstraint(_in("role", ("user", "interviewer")), name="role"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    lld_session_id: Mapped[int] = mapped_column(
        ForeignKey("lld_sessions.id", ondelete="CASCADE"), index=True
    )
    stage: Mapped[str] = mapped_column(String(32))
    role: Mapped[str] = mapped_column(String(16))
    text: Mapped[str] = mapped_column(Text, default="")
    code: Mapped[str | None] = mapped_column(Text, nullable=True)
    diagram_mermaid: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


# ---------------------------------------------------------------- learning state


class ReviewItem(Base):
    __tablename__ = "review_items"
    __table_args__ = (
        CheckConstraint(_in("item_type", ITEM_TYPES), name="item_type"),
        CheckConstraint(_in("reason", REVIEW_REASONS), name="reason"),
        CheckConstraint(_in("status", REVIEW_STATUSES), name="status"),
        Index("ix_review_items_item", "item_type", "item_id", "reason"),  # "the review item of problem P"
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    item_type: Mapped[str] = mapped_column(String(16))
    item_id: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(16), default="scheduled")
    due_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    interval_days: Mapped[int] = mapped_column(Integer)
    clean_streak: Mapped[int] = mapped_column(Integer, default=0)
    last_struggle: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="active", index=True)
    origin_item_id: Mapped[int | None] = mapped_column(
        ForeignKey("review_items.id", ondelete="SET NULL"), nullable=True
    )
    concept_id: Mapped[int | None] = mapped_column(
        ForeignKey("concepts.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class ReviewLog(Base):
    __tablename__ = "review_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    review_item_id: Mapped[int] = mapped_column(
        ForeignKey("review_items.id", ondelete="CASCADE"), index=True
    )
    session_ref: Mapped[str] = mapped_column(String(32), index=True)  # "work:<id>" or "lld:<id>"
    struggle_score: Mapped[int] = mapped_column(Integer)
    new_interval_days: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class ConceptStat(Base):
    __tablename__ = "concept_stats"

    concept_id: Mapped[int] = mapped_column(ForeignKey("concepts.id", ondelete="CASCADE"), primary_key=True)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    clean_day_streak: Mapped[int] = mapped_column(Integer, default=0)
    last_clean_day: Mapped[date | None] = mapped_column(Date, nullable=True)
    mastered_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, onupdate=utcnow)


class ConceptScoreHistory(Base):
    __tablename__ = "concept_score_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    concept_id: Mapped[int] = mapped_column(ForeignKey("concepts.id", ondelete="CASCADE"), index=True)
    score: Mapped[float] = mapped_column(Float)
    at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
