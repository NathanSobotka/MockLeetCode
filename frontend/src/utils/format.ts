import type { Verdict } from '@/api/types'

export const VERDICT_LABEL: Record<Verdict | 'not_run', string> = {
  passed: 'Passed',
  wrong_answer: 'Wrong Answer',
  runtime_error: 'Runtime Error',
  time_limit_exceeded: 'Time Limit Exceeded',
  memory_limit_exceeded: 'Memory Limit Exceeded',
  internal_error: 'Sandbox Error',
  not_run: 'Not run',
}

/** Compact JSON for showing test inputs and outputs. */
export function show(value: unknown): string {
  if (value === undefined) return '—'
  try {
    const s = JSON.stringify(value)
    return s.length > 2000 ? s.slice(0, 2000) + ' …' : s
  } catch {
    return String(value)
  }
}

export function showInput(input: Record<string, unknown>): string {
  return Object.entries(input)
    .map(([k, v]) => `${k} = ${show(v)}`)
    .join('\n')
}

export function capitalize(s: string): string {
  return s.charAt(0).toUpperCase() + s.slice(1)
}

/** Short concept labels for narrow columns (the Bento problem list's 130px concept column). */
const SHORT_CONCEPT: Record<string, string> = {
  'hash-maps': 'Hash Maps',
  'dynamic-programming': 'Dynamic Prog.',
}
export function shortConcept(c: { slug: string; name: string }): string {
  return SHORT_CONCEPT[c.slug] ?? c.name
}

/** Zero-padded problem number ("0015"), or a dash for problems without one. */
export function problemNumber(n: number | null | undefined): string {
  return n === null || n === undefined ? '—' : String(n).padStart(4, '0')
}

/** "Dec 5", or "Sat, Dec 5" with the weekday. A bare "YYYY-MM-DD" from the API is a local
 * calendar day: `new Date('2026-12-05')` would parse it as UTC midnight, which is the evening
 * before in the Americas, so it gets a local midnight time first. */
export function shortDate(iso: string, withWeekday = false): string {
  const d = new Date(/^\d{4}-\d{2}-\d{2}$/.test(iso) ? `${iso}T00:00:00` : iso)
  return d.toLocaleDateString(undefined, { weekday: withWeekday ? 'short' : undefined, month: 'short', day: 'numeric' })
}

/** Difficulty colours of the Bento problem lists (Problems, Interview Prep). */
export const DIFF_COLOR = { hard: '#C8784E', medium: '#F1E6CF', easy: 'rgba(241,230,207,0.7)' } as const

/** A list row's status label and colour; a review that is due outranks the status. */
export function listStatus(p: { due: boolean; status: string }): { text: string; color: string } {
  if (p.due) return { text: 'DUE', color: '#C8784E' }
  if (p.status === 'mastered') return { text: 'MASTERED', color: '#F1E6CF' }
  if (p.status === 'solved') return { text: 'SOLVED', color: '#F1E6CF' }
  if (p.status === 'attempted') return { text: 'TRIED', color: '#C8784E' }
  return { text: '—', color: 'rgba(241,230,207,0.5)' }
}
