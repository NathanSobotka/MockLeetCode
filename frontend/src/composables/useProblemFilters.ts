import { computed } from 'vue'
import { useRoute, useRouter, type LocationQuery } from 'vue-router'
import type { ProblemFilters } from '@/api/client'

const list = (v: LocationQuery[string]): string[] =>
  v === undefined || v === null ? [] : (Array.isArray(v) ? v : [v]).filter((x): x is string => !!x)

const one = (v: LocationQuery[string]): string | undefined => list(v)[0]

/** Parse filters from a route query. Pure, so it is unit-tested. */
export function parseFilters(q: LocationQuery): ProblemFilters {
  const page = Number(one(q.page) ?? 1)
  return {
    difficulty: list(q.difficulty),
    concept: list(q.concept),
    status: list(q.status),
    source: one(q.source),
    starred: one(q.starred) === 'true' || undefined,
    q: one(q.q) ?? '',
    mode: ['debug', 'refactor', 'pattern', 'sql'].includes(one(q.mode) ?? '') ? one(q.mode) : undefined,
    page: Number.isFinite(page) && page > 0 ? Math.floor(page) : 1,
  }
}

/** Build a route query from filters, dropping empty values so URLs stay short. */
export function filtersToQuery(f: ProblemFilters): Record<string, string | string[]> {
  const out: Record<string, string | string[]> = {}
  if (f.difficulty?.length) out.difficulty = f.difficulty
  if (f.concept?.length) out.concept = f.concept
  if (f.status?.length) out.status = f.status
  if (f.source) out.source = f.source
  if (f.starred) out.starred = 'true'
  if (f.q) out.q = f.q
  if (f.mode && f.mode !== 'solve') out.mode = f.mode
  if (f.page && f.page > 1) out.page = String(f.page)
  return out
}

/** Filters live in the URL, so they survive reloads and back/forward. */
export function useProblemFilters() {
  const route = useRoute()
  const router = useRouter()
  const filters = computed(() => parseFilters(route.query))

  function update(patch: Partial<ProblemFilters>, resetPage = true) {
    const next = { ...filters.value, ...patch }
    if (resetPage && !('page' in patch)) next.page = 1
    router.replace({ query: filtersToQuery(next) })
  }

  function toggle(key: 'difficulty' | 'concept' | 'status', value: string) {
    const current = filters.value[key] ?? []
    update({ [key]: current.includes(value) ? current.filter((v) => v !== value) : [...current, value] })
  }

  function clear() {
    // "Clear filters" keeps the practice track you're in.
    router.replace({ query: filters.value.mode ? { mode: filters.value.mode } : {} })
  }

  return { filters, update, toggle, clear }
}
