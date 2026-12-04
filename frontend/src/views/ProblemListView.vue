<script setup lang="ts">
// Problems: port of docs/design/bento/AppProblems.dc.html.
// The mockup only shows the difficulty filter. The other existing filters (search, status,
// source, starred, concept) and paging are kept: concept filtering moves into the BY
// CONCEPT card (each row is a toggle), the rest sits behind a FILTERS control in the list
// header, which opens by itself whenever one of those filters is active. All filter
// state still lives in the URL via useProblemFilters.
import { useTimedPref } from '@/composables/useTimedPref'
import { keepPreviousData, useQuery } from '@tanstack/vue-query'
import { computed, ref, watch } from 'vue'
import { api } from '@/api/client'
import type { ProblemSummary } from '@/api/types'
import AppHeader from '@/components/bento/AppHeader.vue'
import GlassCard from '@/components/bento/GlassCard.vue'
import { useProblemFilters } from '@/composables/useProblemFilters'
import { problemNumber, shortConcept } from '@/utils/format'

const PAGE_SIZE = 50
const { filters, update, toggle, clear } = useProblemFilters()

const { data, isLoading, isError, error, isFetching } = useQuery({
  queryKey: computed(() => ['problems', filters.value]),
  queryFn: () => api.problems({ ...filters.value, mode: filters.value.mode ?? 'solve', page_size: PAGE_SIZE }),
  placeholderData: keepPreviousData,
})
// Totals and per-concept counts (unfiltered) come from the progress endpoint; the
// "pick up where you left off" problem from the dashboard endpoint.
const { data: progress } = useQuery({ queryKey: ['progress'], queryFn: api.progress })
const { data: dash } = useQuery({ queryKey: ['dashboard'], queryFn: api.dashboard })

// ---- difficulty pills (single choice, as in the mockup)
const DIFFS = ['ALL', 'EASY', 'MEDIUM', 'HARD'] as const
function diffOn(label: (typeof DIFFS)[number]) {
  const d = filters.value.difficulty ?? []
  return label === 'ALL' ? d.length === 0 : d.length === 1 && d[0] === label.toLowerCase()
}
function pickDiff(label: (typeof DIFFS)[number]) {
  update({ difficulty: label === 'ALL' ? [] : [label.toLowerCase()] })
}

// ---- secondary filters
const STATUSES = [
  { key: 'new', label: 'NEW' },
  { key: 'attempted', label: 'TRIED' },
  { key: 'solved', label: 'SOLVED' },
  { key: 'mastered', label: 'MASTERED' },
  { key: 'due', label: 'DUE' },
]
const SOURCES = [
  { key: undefined, label: 'ALL' },
  { key: 'original', label: 'ORIGINAL' },
  { key: 'classic', label: 'CLASSIC' },
]
const extraActive = computed(() => {
  const f = filters.value
  return !!(f.status?.length || f.source || f.starred || f.q)
})
const anyActive = computed(() => extraActive.value || !!filters.value.difficulty?.length || !!filters.value.concept?.length)
const panelOpen = ref(extraActive.value)
watch(extraActive, (on) => {
  if (on) panelOpen.value = true
})

// Debounced title search.
const search = ref(filters.value.q ?? '')
let timer: ReturnType<typeof setTimeout> | undefined
watch(search, (v) => {
  clearTimeout(timer)
  timer = setTimeout(() => update({ q: v.trim() }), 250)
})
watch(
  () => filters.value.q,
  (q) => {
    if ((q ?? '') !== search.value.trim()) search.value = q ?? ''
  },
)
function clearAll() {
  clear()
  search.value = ''
}

// ---- rows (the mockup's renderVals colour rules)
const DIFF_COLOR = { hard: '#C8784E', medium: '#F1E6CF', easy: 'rgba(241,230,207,0.7)' } as const
function statusOf(p: ProblemSummary) {
  if (p.due) return { text: 'DUE', color: '#C8784E' }
  if (p.status === 'mastered') return { text: 'MASTERED', color: '#F1E6CF' }
  if (p.status === 'solved') return { text: 'SOLVED', color: '#F1E6CF' }
  if (p.status === 'attempted') return { text: 'TRIED', color: '#C8784E' }
  return { text: '—', color: 'rgba(241,230,207,0.5)' }
}
const rows = computed(() => (data.value?.items ?? []).map((p) => {
  const primary = p.concepts.find((c) => c.primary) ?? p.concepts[0]
  return {
    ...p,
    num: problemNumber(p.number),
    concept: primary ? shortConcept(primary).toUpperCase() : '',
    conceptFull: primary?.name ?? '',
    dc: DIFF_COLOR[p.difficulty],
    st: statusOf(p),
  }
}))
const pages = computed(() => Math.max(1, Math.ceil((data.value?.total ?? 0) / PAGE_SIZE)))
const page = computed(() => filters.value.page ?? 1)

// ---- header line and side cards
const headline = computed(() => {
  const p = progress.value?.progress
  return p ? `${p.total} PROBLEMS · ${p.solved} SOLVED` : ''
})
const resume = computed(() => dash.value?.resume ?? null)
const start = computed(() => (resume.value ? null : dash.value?.recommended ?? null))
const concepts = computed(() => [...(progress.value?.concepts ?? [])]
  .sort((a, b) => a.order - b.order)
  .map((c) => ({
    ...c,
    n: `${c.solved_count}/${c.problem_count}`,
    w: `${c.problem_count ? Math.round((c.solved_count / c.problem_count) * 100) : 0}%`,
    on: filters.value.concept?.includes(c.slug) ?? false,
  })))
const timedPref = useTimedPref()
// Practice tracks (Phases 9-11): one list per kind of problem.
const TRACKS = [
  { mode: 'solve', label: 'ALGORITHMS', title: 'Write the solution from scratch' },
  { mode: 'debug', label: 'DEBUG', title: 'Find and fix the bug in a given program' },
  { mode: 'refactor', label: 'REFACTOR', title: 'Clean up working but messy code without changing what it does' },
  { mode: 'pattern', label: 'PATTERNS', title: 'Implement a design using a named design pattern' },
  { mode: 'sql', label: 'DATABASES', title: 'Write SQL queries against small databases (SQLite)' },
]
</script>

<template>
  <div class="bento-page">
    <div class="bento-glow glow" aria-hidden="true"></div>
    <div class="bento-grid">
      <AppHeader />

      <GlassCard tone="tint" class="title-card span-3">
        <div>
          <p class="m mu" style="margin: 0 0 10px">{{ headline }}&nbsp;</p>
          <h1 class="d" style="margin: 0; font-size: 96px">PROBLEMS.</h1>
        </div>
        <div role="group" aria-label="Filter by difficulty" class="seg">
          <button v-for="f in DIFFS" :key="f" type="button" class="seg-btn" :class="{ on: diffOn(f) }"
                  :aria-pressed="diffOn(f)" @click="pickDiff(f)">{{ f }}</button>
        </div>
      </GlassCard>

      <GlassCard v-if="resume" tone="outline" as="router-link" :to="`/problems/${resume.slug}`" class="resume">
        <p class="m lm" style="margin: 0">PICK UP WHERE YOU LEFT OFF</p>
        <div class="d resume-title">{{ problemNumber(resume.number) }} {{ resume.title.toUpperCase() }}</div>
        <span class="btn-primary btn-sm" style="align-self: flex-start">RESUME</span>
      </GlassCard>
      <GlassCard v-else-if="start" tone="outline" as="router-link" :to="`/problems/${start.slug}`" class="resume">
        <p class="m lm" style="margin: 0">START HERE</p>
        <div class="d resume-title">{{ start.title.toUpperCase() }}</div>
        <span class="btn-primary btn-sm" style="align-self: flex-start">START</span>
      </GlassCard>
      <GlassCard v-else tone="outline" class="resume">
        <p class="m lm" style="margin: 0">PICK UP WHERE YOU LEFT OFF</p>
        <div class="d resume-title">ALL CAUGHT UP</div>
        <p class="mu" style="margin: 0; font-size: 13px">Nothing half-finished. Pick any problem from the list.</p>
      </GlassCard>

      <GlassCard tone="dark" class="list-card span-3">
        <div class="list-head">
          <div role="group" aria-label="Practice track" class="tracks">
            <button v-for="t in TRACKS" :key="t.mode" type="button" class="m link-btn track"
                    :class="{ on: (filters.mode ?? 'solve') === t.mode }" :aria-pressed="(filters.mode ?? 'solve') === t.mode"
                    :title="t.title" @click="update({ mode: t.mode === 'solve' ? undefined : t.mode })">{{ t.label }}</button>
          </div>
          <span class="head-right">
            <button type="button" class="m link-btn" :class="{ 'timer-on': timedPref }" :aria-pressed="timedPref"
                    title="Time new attempts (time over the target adds to the struggle score). Off = no clock."
                    @click="timedPref = !timedPref">⏱ TIMER {{ timedPref ? 'ON' : 'OFF' }}</button>
            <button type="button" class="m link-btn" :aria-expanded="panelOpen" aria-controls="more-filters"
                    @click="panelOpen = !panelOpen">FILTERS {{ panelOpen ? '−' : '+' }}</button>
            <span class="m mu">{{ data?.total ?? 0 }} SHOWN<template v-if="isFetching"> · …</template></span>
          </span>
        </div>

        <div v-if="panelOpen" id="more-filters" class="more">
          <input v-model="search" type="search" class="search" placeholder="Search titles…" aria-label="Search titles" />
          <div role="group" aria-label="Filter by status" class="seg">
            <button v-for="s in STATUSES" :key="s.key" type="button" class="seg-btn"
                    :class="{ on: filters.status?.includes(s.key) }" :aria-pressed="!!filters.status?.includes(s.key)"
                    @click="toggle('status', s.key)">{{ s.label }}</button>
          </div>
          <div role="group" aria-label="Filter by source" class="seg">
            <button v-for="s in SOURCES" :key="s.label" type="button" class="seg-btn"
                    :class="{ on: filters.source === s.key }" :aria-pressed="filters.source === s.key"
                    @click="update({ source: s.key })">{{ s.label }}</button>
          </div>
          <div class="seg">
            <button type="button" class="seg-btn" :class="{ on: !!filters.starred }" :aria-pressed="!!filters.starred"
                    @click="update({ starred: !filters.starred || undefined })">★ STARRED</button>
          </div>
          <button v-if="anyActive" type="button" class="btn-secondary btn-sm" @click="clearAll">Clear filters</button>
        </div>

        <p v-if="isError" class="msg" style="color: #c8784e">Could not load problems: {{ (error as Error)?.message }}</p>
        <p v-else-if="isLoading" class="m mu msg">LOADING…</p>
        <p v-else-if="!rows.length" class="mu msg">No problems match these filters.</p>
        <div v-if="rows.length" class="scroll rows" role="region" aria-label="Problem list" tabindex="0">
        <RouterLink v-for="p in rows" :key="p.slug" :to="`/problems/${p.slug}`" class="pill-row prow">
          <span class="m mu" style="width: 36px">{{ p.num }}</span>
          <span class="ptitle">{{ p.title }}<span v-if="p.starred" class="star" aria-label="starred"> ★</span></span>
          <span class="m mu pconcept" :title="p.conceptFull">{{ p.concept }}</span>
          <span class="m" style="width: 64px" :style="{ color: p.dc }">{{ p.difficulty.toUpperCase() }}</span>
          <span class="m pstatus" :style="{ color: p.st.color }">{{ p.st.text }}</span>
        </RouterLink>
        </div>

        <nav v-if="pages > 1" class="pager" aria-label="Pages">
          <button type="button" class="btn-secondary btn-sm" :disabled="page <= 1"
                  @click="update({ page: page - 1 }, false)">‹ Prev</button>
          <span class="m mu">PAGE {{ page }} / {{ pages }}</span>
          <button type="button" class="btn-secondary btn-sm" :disabled="page >= pages"
                  @click="update({ page: page + 1 }, false)">Next ›</button>
        </nav>
      </GlassCard>

      <GlassCard tone="outline" class="concepts">
        <h2 class="d" style="margin: 0; font-size: 36px">BY CONCEPT</h2>
        <div class="scroll clist" role="region" aria-label="Concepts" tabindex="0">
        <button v-for="c in concepts" :key="c.slug" type="button" class="crow" :class="{ on: c.on }"
                :aria-pressed="c.on" :title="c.on ? `Stop filtering by ${c.name}` : `Show only ${c.name}`"
                @click="toggle('concept', c.slug)">
          <span class="cname"><span>{{ c.name }}</span><span class="m lm">{{ c.n }}</span></span>
          <span class="ctrack"><span class="cfill" :style="{ width: c.w }"></span></span>
        </button>
        </div>
      </GlassCard>
    </div>
  </div>
</template>

<style scoped>
.link-btn.timer-on {
  color: #f1e6cf;
  text-decoration: underline;
}
.glow {
  background: radial-gradient(640px 520px at 25% 30%, rgba(109, 0, 26, 0.95), transparent 70%),
    radial-gradient(560px 460px at 80% 45%, rgba(109, 0, 26, 0.65), transparent 70%),
    radial-gradient(520px 320px at 70% 100%, rgba(241, 230, 207, 0.12), transparent 70%);
}
.title-card {
  grid-column: span 3;
  padding: 28px 30px;
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 20px;
}
.seg {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding: 4px;
  border-radius: 999px;
  background: rgba(0, 0, 0, 0.25);
}
.seg-btn {
  height: 44px;
  padding: 0 18px;
  border: 0;
  border-radius: 999px;
  cursor: pointer;
  font: 600 12px Inter, sans-serif;
  letter-spacing: 0.1em;
  background: transparent;
  color: rgba(241, 230, 207, 0.75);
}
.seg-btn.on {
  background: #f1e6cf;
  color: #0a0a0b;
}
.seg-btn:focus-visible,
.crow:focus-visible,
.link-btn:focus-visible {
  outline: 2px solid #c8784e;
  outline-offset: 2px;
}
.resume {
  padding: 24px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 16px;
  color: #f1e6cf;
}
.resume-title {
  font-size: 40px;
}
.list-card {
  grid-column: span 3;
  padding: 22px 24px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.tracks {
  display: flex;
  gap: 2px;
}
.link-btn.track {
  padding: 0 8px;
  color: rgba(241, 230, 207, 0.7);
}
.link-btn.track.on {
  color: #f1e6cf;
  text-decoration: underline;
  text-underline-offset: 4px;
}
.list-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0 18px 6px;
}
.head-right {
  display: flex;
  align-items: center;
  gap: 18px;
}
/* Looks like the mockup's small text link, but keeps a 44px tall hit area without
   changing the header's height (negative margins absorb the extra). */
.link-btn {
  min-height: 44px;
  margin: -15px 0;
  padding: 0 4px;
  border: 0;
  background: transparent;
  color: #f1e6cf;
  cursor: pointer;
}
.more {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  padding: 4px 0 10px;
}
.search {
  height: 44px;
  min-width: 220px;
  flex: 1;
  padding: 0 18px;
  border: 1px solid rgba(241, 230, 207, 0.16);
  border-radius: 999px;
  background: rgba(0, 0, 0, 0.25);
  color: #f1e6cf;
  font: 500 14px Inter, sans-serif;
}
.search::placeholder {
  color: rgba(241, 230, 207, 0.5);
}
.msg {
  margin: 0;
  padding: 12px 18px;
}
.prow {
  min-height: 48px;
  padding: 0 18px;
}
.ptitle {
  flex: 1;
  min-width: 0;
  font-size: 14px;
  font-weight: 500;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.star {
  color: #c8784e;
}
.pconcept {
  width: 130px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.pstatus {
  width: 70px;
  text-align: right;
}
.pager {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 16px;
  padding-top: 10px;
}
.concepts {
  padding: 24px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  align-self: start;
}
/* Long lists scroll inside their card (desktop): the header, filters and pager stay put. */
.scroll {
  display: flex;
  flex-direction: column;
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-width: thin;
  scrollbar-color: rgba(241, 230, 207, 0.25) transparent;
  border-radius: 14px;
}
.scroll:focus-visible {
  outline: 2px solid #c8784e;
  outline-offset: 4px;
}
.rows {
  gap: 8px;
  max-height: max(320px, calc(100vh - 380px));
  padding-right: 6px;
}
.clist {
  gap: 14px;
  max-height: max(320px, calc(100vh - 300px));
  padding-right: 8px;
}
/* Each concept row is a filter toggle; at rest it looks exactly like the mockup row. */
.crow {
  display: block;
  width: 100%;
  margin: 0;
  padding: 0;
  border: 0;
  border-radius: 12px;
  background: transparent;
  color: #f1e6cf;
  text-align: left;
  font: inherit;
  cursor: pointer;
}
.crow.on .cname > span:first-child {
  color: #c8784e;
}
.crow.on .cfill {
  background: #c8784e;
}
.cname {
  display: flex;
  justify-content: space-between;
  font-size: 13px;
  font-weight: 600;
  margin-bottom: 6px;
}
.ctrack {
  display: block;
  height: 8px;
  border-radius: 999px;
  background: rgba(241, 230, 207, 0.12);
}
.cfill {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: #f1e6cf;
}
/* Phones (not in the mockups): pill groups become even grids instead of wrapping into
   a blob, and each problem row puts its title on a line of its own. */
@media (max-width: 700px) {
  .title-card h1 {
    font-size: clamp(64px, 18vw, 96px) !important;
  }
  .seg {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(56px, 1fr));
    width: 100%;
    border-radius: 26px;
  }
  .seg-btn {
    padding: 0 6px;
    font-size: 11px;
    letter-spacing: 0.06em;
  }
  .pconcept {
    display: none;
  }
  .prow {
    flex-wrap: wrap;
    row-gap: 4px;
    padding: 12px 18px;
    border-radius: 24px;
  }
  .ptitle {
    order: -1;
    flex-basis: 100%;
    white-space: normal;
  }
  .pstatus {
    margin-left: auto;
  }
}
</style>
