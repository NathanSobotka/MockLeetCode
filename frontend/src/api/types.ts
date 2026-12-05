export type Difficulty = 'easy' | 'medium' | 'hard'
export type Status = 'new' | 'attempted' | 'solved' | 'mastered'
export type Verdict =
  | 'passed'
  | 'wrong_answer'
  | 'runtime_error'
  | 'time_limit_exceeded'
  | 'memory_limit_exceeded'
  | 'internal_error'

export interface ConceptRef {
  slug: string
  name: string
  primary: boolean
}

export interface Concept {
  slug: string
  name: string
  tier: 'foundation' | 'core' | 'advanced'
  order: number
  description: string
  problem_count: number
}

export interface ProblemSummary {
  number: number | null
  slug: string
  title: string
  difficulty: Difficulty
  source: 'original' | 'classic'
  leetcode_url: string | null
  leetcode_number: number | null
  concepts: ConceptRef[]
  status: Status
  starred: boolean
  due: boolean
  mode: PracticeMode
}

/** Interview Prep: a commonly reported interview question, with the companies it's reported at. */
export interface InterviewPrepItem extends ProblemSummary {
  rank: number // 1 = most commonly reported
  companies: string[] // company keys, most frequent first
  classic: string | null // the name it's known by in interviews, when the title here differs
}
export interface InterviewPrepData {
  companies: { key: string; name: string; count: number }[] // most listed questions first
  items: InterviewPrepItem[]
}

/** Phases 9-11: what kind of practice a problem is. */
export type PracticeMode = 'solve' | 'debug' | 'refactor' | 'pattern' | 'sql'

export interface CodeMetrics {
  lines: number
  functions: number
  longest_function: number
  max_nesting: number
  branches: number
  duplicate_lines: number
  short_names: number
}

/** The quality half of a debug / refactor / pattern Submit (null for ordinary problems).
 * `score` (0-100) is the measured part until an AI rubric review completes it. */
export type Quality =
  | { type: 'debug'; lines_changed: number; ideal_lines: number; fix_score: number | null; score: number | null; note: string; rubric_pct?: number }
  | { type: 'refactor'; before: CodeMetrics | null; after: CodeMetrics | null; metric_score: number | null; score: number | null; goals: string[]; rubric_pct?: number }
  | { type: 'pattern'; pattern: string | null; structure_issues: string[]; structure_ok: boolean; structure_score: number | null; score: number | null; rubric_pct?: number }

export interface ProblemPage {
  items: ProblemSummary[]
  total: number
  page: number
  page_size: number
}

export interface Param {
  name: string
  type: string
}

export interface ProblemDetail {
  number: number | null
  slug: string
  title: string
  difficulty: Difficulty
  kind: 'function' | 'class' | 'sql'
  /** The editor language: 'sql' for Databases problems, otherwise 'python'. */
  language?: string
  source: 'original' | 'classic'
  mode: PracticeMode
  refactor_goals: string[]
  pattern: string | null
  leetcode_url: string | null
  leetcode_number: number | null
  lists: string[]
  concepts: ConceptRef[]
  description_md: string
  constraints_md: string
  examples: { input: Record<string, unknown>; output: unknown; explanation?: string | null }[]
  signature: { function?: string; class_name?: string; params?: Param[]; returns?: string }
  starter_code: Record<string, string>
  time_limit_ms: number
  visible_tests: { input: Record<string, unknown>; expected: unknown }[]
  hidden_test_count: number
  progress: {
    status: Status
    starred: boolean
    notes_md: string
    last_code: string | null
    code_saved_at: string | null // when last_code was saved (autosave, Run or Submit)
    attempts_count: number
    solve_count: number
  }
}

export interface CaseResult {
  index: number
  status: Verdict | 'not_run'
  input: Record<string, unknown>
  expected: unknown
  actual: unknown
  stdout: string
  error: string | null
  ms: number | null
  hidden: boolean
  custom: boolean
}

export interface RunResult {
  submission_id: number
  session_id: number
  mode: 'run' | 'submit'
  verdict: Verdict
  passed: number
  total: number
  runtime_ms: number | null
  message: string | null
  failing_case: (Omit<CaseResult, 'status' | 'ms'> & { index: number }) | null
  cases: CaseResult[]
  sandbox_mode: string
  quality?: Quality | null
}

export interface SubmissionRow {
  id: number
  mode: 'run' | 'submit'
  verdict: Verdict
  passed: number
  total: number
  runtime_ms: number | null
  language: string
  code: string
  created_at: string
}

export interface Meta {
  sandbox_mode: 'docker' | 'local'
  languages: { key: string; name: string; monaco: string }[]
}

// ---------------------------------------------------------------- phase 2

export interface WorkSessionInfo {
  id: number
  status: 'in_progress' | 'solved' | 'gave_up' | 'abandoned'
  active_seconds: number
  failed_submissions: number
  max_help_level: number
  has_passing_submit: boolean
  started_at: string
  /** optional timer: false = untimed (no clock, no overtime points) */
  timed: boolean
  /** active_seconds when the timer was switched on (0 = from the start); null if untimed */
  timer_from_seconds: number | null
}

export interface ConceptChange {
  slug: string
  name: string
  score: number | null
  previous_score: number | null
  weak: boolean
  clean_day_streak: number
  became_mastered: boolean
  lost_mastery: boolean
}

export interface FinishResult {
  session_id: number
  status: 'solved' | 'gave_up'
  struggle: number
  breakdown: { total: number; help: number; failed: number; overtime: number; confidence: number; gave_up: boolean }
  clean: boolean
  interval_days: number
  clean_streak: number
  next_review_at: string
  problem_status: Status
  concepts: ConceptChange[]
  variant_problem_slug: string | null
}

export interface DueReview {
  review_item_id: number
  item_type: 'problem' | 'lld'
  slug: string
  title: string
  difficulty: Difficulty
  reason: 'scheduled' | 'variant'
  last_struggle: number | null
  interval_days: number
  due_day: string
  days_overdue: number
}

export interface ConceptOverview {
  slug: string
  name: string
  tier: 'foundation' | 'core' | 'advanced'
  order: number
  score: number | null
  attempts: number
  mastered: boolean
  weak: boolean
  clean_day_streak: number
  status: 'mastered' | 'weak' | 'in_progress' | 'available' | 'locked'
  problem_count: number
  solved_count: number
  prereqs: string[]
}

export interface ProgressCounts {
  solved: number
  total: number
  attempted: number
  mastered: number
  by_difficulty: Record<Difficulty, { solved: number; total: number }>
}

export interface ProblemCard {
  id: number
  number: number | null
  slug: string
  title: string
  difficulty: Difficulty
  concept: { slug: string; name: string } | null
}
export interface Acceptance {
  submits: number
  accepted: number
  pct: number | null
}
export interface Dashboard {
  today: string
  resume: ProblemCard | null
  up_next: ProblemCard[]
  acceptance: Acceptance
  sessions_total: number
  week_minutes: { date: string; minutes: number }[]
  timezone: string
  due_reviews: DueReview[]
  recommended: { slug: string; title: string; difficulty: Difficulty; concept: { slug: string; name: string }; reason: string } | null
  weak_concepts: ConceptOverview[]
  concepts_started: number
  concepts_mastered: number
  concepts_total: number
  goal: { daily: number; solved_today: number; minutes_today: number }
  streak: { current: number; longest: number }
  progress: ProgressCounts
}

export interface HeatDay {
  date: string
  submissions: number
  solved: number
}

export interface WeekTotal {
  week_start: string
  solved: number
  minutes: number
  submissions: number
}

export interface ProgressData {
  today: string
  progress: ProgressCounts
  acceptance: Acceptance
  concepts: ConceptOverview[]
  heatmap: HeatDay[]
  streak: { current: number; longest: number; active_days: number }
  weekly: WeekTotal[]
  lists: { key: string; name: string; total: number; solved: number }[]
}

export interface UserSettings {
  timezone: string
  daily_goal: number
  preferred_language: string
}

// ---------------------------------------------------------------- phase 3

export type LlmProviderKey = 'anthropic' | 'openai' | 'gemini' | 'openai_compatible'

/** One AI provider the backend knows. `configured` = its key is in .env (the key itself never comes here). */
export interface LlmProviderInfo {
  key: LlmProviderKey
  label: string
  configured: boolean
  key_env: string
  key_url: string
  default_model: string | null
  free_tier: boolean
}

export interface LlmStatus {
  provider: LlmProviderKey | 'fake'
  /** null = a model still has to be picked for this provider */
  model: string | null
  key_configured: boolean
  providers: LlmProviderInfo[]
  test_mode: boolean
}

export type CodeReview = ClassicReview | RubricReview

/** Phases 9-11: debug / refactor / pattern reviews score a rubric (0-4 per category). */
export interface RubricReview {
  kind: 'rubric'
  mode: 'debug' | 'refactor' | 'pattern'
  submission_id: number
  model: string
  created_at: string
  categories: Record<string, string>
  scores: Record<string, { score: number; reason: string }>
  summary: string
  strengths: string[]
  improvements: string[]
  quality?: Quality | null
}

export interface ClassicReview {
  kind?: undefined
  submission_id: number
  model: string
  created_at: string
  summary: string
  complexity: {
    your_time: string
    your_space: string
    best_time: string
    best_space: string
    rating: 'optimal' | 'near_optimal' | 'suboptimal'
    explanation: string
  }
  strengths: string[]
  improvements: { area: 'efficiency' | 'readability' | 'naming' | 'edge_cases' | 'style'; issue: string; suggestion: string }[]
  better_approach: { needed: boolean; idea: string; worked_example: string }
}

export interface HelpMessage {
  id: number
  role: 'user' | 'assistant'
  level: number
  content: string
  created_at: string
}

export interface HelpState {
  level: number
  max_level: number
  level_names: Record<string, string>
  solution_confirmed: boolean
  messages: HelpMessage[]
}

export interface ChatState {
  open_mode: boolean
  messages: { id: number; role: 'user' | 'assistant'; content: string; created_at: string }[]
}

// ---------------------------------------------------------------- LLD
export interface LldQuestionRow {
  slug: string
  title: string
  difficulty: 'easy' | 'medium' | 'hard'
  attempts: number
  last_struggle: number | null
  best_rubric_pct: number | null
  in_progress_session_id: number | null
  next_review_day: string | null
  mastered: boolean
}

export interface LldMessage {
  id: number
  stage: string
  role: 'user' | 'interviewer'
  text: string
  code: string | null
  diagram: string | null
  created_at: string
}

export interface LldGrading {
  scores: Record<string, { score: number; reason: string }>
  summary: string
  strengths: string[]
  improvements: string[]
}

export interface LldSessionState {
  id: number
  status: 'in_progress' | 'solved' | 'gave_up' | 'abandoned'
  current_stage: string
  stage_index: number
  active_seconds: number
  max_help_level: number
  question: {
    slug: string
    title: string
    difficulty: 'easy' | 'medium' | 'hard'
    target_minutes: number
    prompt_md: string
    stages: { key: string; goal: string }[]
    rubric_categories: string[]
  }
  new_requirement_md: string | null
  messages: LldMessage[]
  result: { struggle: number | null; rubric_pct: number | null; grading: LldGrading | null } | null
  reference_design_md: string | null
}

export interface LldFinishResult {
  status: 'solved' | 'gave_up'
  struggle: number
  rubric_pct: number | null
  clean: boolean
  interval_days: number
  next_review_at: string
  mastered: boolean
}

export interface WalkthroughState {
  available: boolean // only after Give Up
  started: boolean
  step: number // 1-based; total + 1 when finished
  total: number
  finished: boolean
  step_done: boolean // the coach marked the current step as covered
  steps: { key: string; title: string }[]
  messages: { id: number; role: 'user' | 'assistant'; step: number; content: string; created_at: string }[]
}

// ---------------------------------------------------------------- Roadmap / History
export type ConceptStatus = 'mastered' | 'weak' | 'in_progress' | 'available' | 'locked'

export interface RoadmapConcept {
  slug: string
  name: string
  tier: string
  order: number
  description: string
  score: number | null
  attempts: number
  mastered: boolean
  weak: boolean
  clean_day_streak: number
  status: ConceptStatus
  /** Roadmap: problems whose MAIN concept this is (each problem counted once, so concepts add up to their tier). */
  problem_count: number
  /** Roadmap: every problem tagged with this concept, including ones where it's a secondary idea. */
  tagged_count?: number
  has_lesson?: boolean
  solved_count: number
  prereqs: string[]
}

export type Track = 'algorithms' | 'debugging' | 'refactoring' | 'patterns' | 'databases'

export interface RoadmapData {
  track: Track
  tiers: { tier: string; solved: number; total: number; mastered: number; concepts: RoadmapConcept[] }[]
  tracks: { track: Track; solved: number; total: number; concepts: number }[]
}

/** The Learn page: one concept's lesson and its practice problems (easiest first). */
export interface ConceptLesson {
  slug: string
  name: string
  track: Track
  tier: string
  description: string
  lesson_md: string
  problems: { slug: string; number: number | null; title: string; difficulty: Difficulty; mode: PracticeMode; status: Status }[]
}

export interface HistoryItem {
  kind: 'problem' | 'lld'
  id: number
  slug: string
  title: string
  difficulty: 'easy' | 'medium' | 'hard'
  status: 'in_progress' | 'solved' | 'gave_up' | 'abandoned'
  started_at: string
  ended_at: string | null
  active_seconds: number
  struggle: number | null
  max_help_level: number
  submits: number // problems: submits; LLD: answers given
  last_verdict: string | null
  rubric_pct: number | null
  is_review: boolean
}

export interface HistoryPage {
  total: number
  items: HistoryItem[]
}

export interface HistorySubmission {
  id: number
  mode: 'run' | 'submit'
  verdict: string
  passed: number
  total: number
  runtime_ms: number | null
  language: string
  code: string
  failing_case: Record<string, unknown> | null
  created_at: string
  review: Omit<ClassicReview, 'submission_id' | 'model' | 'created_at'> | Omit<RubricReview, 'submission_id' | 'model' | 'created_at'> | null
}

export interface HistorySessionDetail {
  kind: 'problem'
  id: number
  problem: { slug: string; title: string; difficulty: string }
  status: string
  started_at: string
  ended_at: string | null
  active_seconds: number
  struggle: number | null
  confidence: number | null
  max_help_level: number
  failed_submissions: number
  scheduled: { interval_days: number; at: string } | null
  submissions: HistorySubmission[]
}

export interface HistoryTrends {
  struggle: { kind: 'problem' | 'lld'; id: number; title: string; at: string; struggle: number }[]
  concepts: { slug: string; name: string; points: { at: string; score: number }[] }[]
}
