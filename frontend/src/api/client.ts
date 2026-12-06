import type {
  ChatState,
  CodeReview,
  Concept,
  HelpState,
  LlmStatus,
  Dashboard,
  FinishResult,
  ProgressData,
  UserSettings,
  WorkSessionInfo,
  Meta,
  ProblemDetail,
  ProblemPage,
  RunResult,
  SubmissionRow,
  WalkthroughState,
  LldFinishResult,
  LldQuestionRow,
  LldSessionState,
  HistoryPage,
  HistorySessionDetail,
  HistoryTrends,
  RoadmapData,
  ConceptLesson,
  Track,
  InterviewPrepData,
} from './types'
import { queryClient } from './queryClient'

export class ApiError extends Error {
  /** Machine-readable reason from the backend, e.g. "confirm_required". */
  code: string | null = null
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

/** `quiet`: a write that changes nothing other pages show (the editor autosave), so cached
 * queries stay fresh. */
/** Shown wherever a call fails because the backend isn't there (one message, every page). */
export const SERVER_DOWN = 'Could not reach the server. Is the backend running? (uvicorn on :8000)'

async function request<T>(path: string, init?: RequestInit, { quiet = false } = {}): Promise<T> {
  let res: Response
  try {
    res = await fetch(path, {
      ...init,
      headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
    })
  } catch {
    // The request never got an answer (the dev server itself is down): fetch says only
    // "Failed to fetch", which tells a student nothing.
    throw new ApiError(0, SERVER_DOWN)
  }
  // Vite's proxy answers 502 (text/plain) when the backend behind it is stopped; a gateway may
  // say 503/504. Our backend's own errors are always JSON (a 503 "no AI key" included), so a
  // non-JSON gateway status means the backend isn't reachable.
  if ([502, 503, 504].includes(res.status) && !(res.headers.get('Content-Type') ?? '').includes('json')) {
    throw new ApiError(res.status, SERVER_DOWN)
  }
  if (!res.ok) {
    let detail = res.statusText
    let code: string | null = null
    try {
      const body = await res.json()
      if (typeof body.detail === 'string') detail = body.detail
      else if (body.detail && typeof body.detail.message === 'string') {
        detail = body.detail.message
        code = body.detail.code ?? null
      } else detail = JSON.stringify(body.detail)
    } catch {
      /* not JSON */
    }
    const err = new ApiError(res.status, detail)
    err.code = code
    throw err
  }
  // A write may change any page's numbers (a solve moves the dashboard, the roadmap and the
  // review queue). Mark every cached query stale, but refetch none now: each page refetches
  // when it is next shown. One rule here instead of an invalidation list after every call.
  if (!quiet && (init?.method ?? 'GET') !== 'GET') void queryClient.invalidateQueries({ refetchType: 'none' })
  return res.json() as Promise<T>
}

export interface ProblemFilters {
  difficulty?: string[]
  concept?: string[]
  status?: string[]
  source?: string
  starred?: boolean
  q?: string
  page?: number
  page_size?: number
  /** practice track: solve (default) | debug | refactor | pattern */
  mode?: string
}

export function toQuery(f: ProblemFilters): string {
  const p = new URLSearchParams()
  for (const [key, value] of Object.entries(f)) {
    if (value === undefined || value === null || value === '' || value === false) continue
    if (Array.isArray(value)) value.forEach((v) => p.append(key, String(v)))
    else p.set(key, String(value))
  }
  const s = p.toString()
  return s ? `?${s}` : ''
}

export const api = {
  meta: () => request<Meta>('/api/meta'),
  concepts: () => request<Concept[]>('/api/concepts'),
  problems: (f: ProblemFilters) => request<ProblemPage>(`/api/problems${toQuery(f)}`),
  problem: (slug: string) => request<ProblemDetail>(`/api/problems/${slug}`),
  interviewPrep: () => request<InterviewPrepData>('/api/interview-prep'),
  run: (slug: string, code: string, language: string, customInputs: Record<string, unknown>[]) =>
    request<RunResult>(`/api/problems/${slug}/run`, {
      method: 'POST',
      body: JSON.stringify({ code, language, custom_inputs: customInputs }),
    }),
  submit: (slug: string, code: string, language: string) =>
    request<RunResult>(`/api/problems/${slug}/submit`, {
      method: 'POST',
      body: JSON.stringify({ code, language }),
    }),
  submissions: (slug: string) => request<SubmissionRow[]>(`/api/problems/${slug}/submissions`),
  saveCode: (slug: string, code: string, keepalive = false) =>
    request<{ code_saved_at: string }>(`/api/problems/${slug}/code`, { method: 'PUT', body: JSON.stringify({ code }), keepalive }, { quiet: true }),
  patchProgress: (slug: string, body: { starred?: boolean; notes_md?: string }) =>
    request<{ starred: boolean; notes_md: string; status: string }>(`/api/problems/${slug}/progress`, {
      method: 'PATCH',
      body: JSON.stringify(body),
    }),
  openSession: (slug: string, timed = false) =>
    request<WorkSessionInfo>(`/api/problems/${slug}/session`, { method: 'POST', body: JSON.stringify({ timed }) }),
  startTimer: (sessionId: number) => request<WorkSessionInfo>(`/api/sessions/${sessionId}/timer`, { method: 'POST' }),
  heartbeat: (sessionId: number, seconds: number) =>
    request<{ active_seconds: number; status: string }>(`/api/sessions/${sessionId}/heartbeat`, {
      method: 'POST',
      body: JSON.stringify({ seconds }),
    }),
  finish: (sessionId: number, outcome: 'solved' | 'gave_up', confidence?: number) =>
    request<FinishResult>(`/api/sessions/${sessionId}/finish`, {
      method: 'POST',
      body: JSON.stringify({ outcome, confidence: confidence ?? null }),
    }),
  llmStatus: () => request<LlmStatus>('/api/llm/status'),
  /** Save the Settings page choice; provider null = back to LLM_PROVIDER / LLM_MODEL from .env. */
  llmChoose: (provider: string | null, model: string | null) =>
    request<LlmStatus>('/api/llm/choice', { method: 'PUT', body: JSON.stringify({ provider, model }) }),
  llmModels: (provider: string) =>
    request<{ provider: string; models: string[] }>(`/api/llm/models?provider=${encodeURIComponent(provider)}`),
  llmTest: (provider: string, model: string) =>
    request<{ ok: boolean; reply: string }>('/api/llm/test', { method: 'POST', body: JSON.stringify({ provider, model }) }),
  review: (submissionId: number, force = false) =>
    request<CodeReview>(`/api/submissions/${submissionId}/review${force ? '?force=true' : ''}`, { method: 'POST' }),
  help: (sessionId: number) => request<HelpState>(`/api/sessions/${sessionId}/help`),
  helpNext: (sessionId: number, code: string, confirmSolution = false) =>
    request<HelpState>(`/api/sessions/${sessionId}/help/next`, {
      method: 'POST',
      body: JSON.stringify({ code, confirm_solution: confirmSolution }),
    }),
  helpAsk: (sessionId: number, question: string, code: string) =>
    request<HelpState>(`/api/sessions/${sessionId}/help/ask`, {
      method: 'POST',
      body: JSON.stringify({ question, code }),
    }),
  chat: (sessionId: number) => request<ChatState>(`/api/sessions/${sessionId}/chat`),
  sendChat: (sessionId: number, message: string, code: string) =>
    request<ChatState>(`/api/sessions/${sessionId}/chat`, {
      method: 'POST',
      body: JSON.stringify({ message, code }),
    }),
  // Roadmap / History
  roadmap: (track: Track = 'algorithms') => request<RoadmapData>(`/api/roadmap?track=${track}`),
  concept: (slug: string) => request<ConceptLesson>(`/api/concepts/${encodeURIComponent(slug)}`),
  history: (params: { kind?: 'problem' | 'lld'; status?: string; limit?: number; offset?: number } = {}) => {
    const q = new URLSearchParams()
    for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== '') q.set(k, String(v))
    const qs = q.toString()
    return request<HistoryPage>(`/api/history${qs ? `?${qs}` : ''}`)
  },
  historyTrends: () => request<HistoryTrends>('/api/history/trends'),
  historySession: (id: number) => request<HistorySessionDetail>(`/api/history/sessions/${id}`),
  // LLD interviews
  lldQuestions: () => request<LldQuestionRow[]>('/api/lld/questions'),
  lldOpen: (slug: string) => request<LldSessionState>(`/api/lld/questions/${slug}/session`, { method: 'POST' }),
  lldSession: (id: number) => request<LldSessionState>(`/api/lld/sessions/${id}`),
  lldSend: (id: number, body: { text: string; code?: string; diagram?: string }) =>
    request<LldSessionState>(`/api/lld/sessions/${id}/messages`, { method: 'POST', body: JSON.stringify(body) }),
  lldAdvance: (id: number) => request<LldSessionState>(`/api/lld/sessions/${id}/advance`, { method: 'POST' }),
  lldHeartbeat: (id: number, seconds: number) =>
    request<{ active_seconds: number; status: string }>(`/api/lld/sessions/${id}/heartbeat`, {
      method: 'POST',
      body: JSON.stringify({ seconds }),
    }),
  lldFinish: (id: number, outcome: 'solved' | 'gave_up', confidence?: number) =>
    request<{ finish: LldFinishResult; session: LldSessionState }>(`/api/lld/sessions/${id}/finish`, {
      method: 'POST',
      body: JSON.stringify({ outcome, confidence }),
    }),
  lldHelp: (id: number) => request<HelpState>(`/api/lld/sessions/${id}/help`),
  lldHelpNext: (id: number, confirmSolution = false) =>
    request<HelpState>(`/api/lld/sessions/${id}/help/next`, {
      method: 'POST',
      body: JSON.stringify({ confirm_solution: confirmSolution }),
    }),
  lldHelpAsk: (id: number, question: string) =>
    request<HelpState>(`/api/lld/sessions/${id}/help/ask`, { method: 'POST', body: JSON.stringify({ question }) }),
  // Walkthrough (only after Give Up). lld=true targets /api/lld/sessions/...
  walkthrough: (sessionId: number, lld = false) =>
    request<WalkthroughState>(`/api${lld ? '/lld' : ''}/sessions/${sessionId}/walkthrough`),
  walkAction: (
    sessionId: number,
    action: 'start' | 'reply' | 'stuck' | 'next',
    body: { message?: string; code?: string },
    lld = false,
  ) =>
    request<WalkthroughState>(`/api${lld ? '/lld' : ''}/sessions/${sessionId}/walkthrough/${action}`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  dashboard: () => request<Dashboard>('/api/dashboard'),
  progress: () => request<ProgressData>('/api/progress'),
  settings: () => request<UserSettings>('/api/settings'),
  patchSettings: (body: Partial<Pick<UserSettings, 'timezone' | 'daily_goal'>>) =>
    request<UserSettings>('/api/settings', { method: 'PATCH', body: JSON.stringify(body) }),
}
