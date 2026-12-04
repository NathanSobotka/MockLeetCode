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
