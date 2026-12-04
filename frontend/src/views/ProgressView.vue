<script setup lang="ts">
// Progress: port of docs/design/bento/AppProgress.dc.html. Row 1 and 2 follow the mockup
// (solved, acceptance ring, 12-week activity, by difficulty, by concept, recent attempts).
// Row 3 keeps what the old page showed that the mockup has no room for: weekly charts
// (with a table view), totals, and interview-list progress. Recent attempts link to History.
import { useQuery } from '@tanstack/vue-query'
import { computed, ref } from 'vue'
import { api } from '@/api/client'
import type { ConceptOverview, HeatDay, HistoryItem } from '@/api/types'
import AcceptanceRing from '@/components/bento/AcceptanceRing.vue'
import AppHeader from '@/components/bento/AppHeader.vue'
import GlassCard from '@/components/bento/GlassCard.vue'
import BarChart from '@/components/charts/BarChart.vue'
import { heatLevel } from '@/components/charts/heatmap'

const { data, isLoading, isError, error } = useQuery({ queryKey: ['progress'], queryFn: api.progress })
const { data: recent } = useQuery({ queryKey: ['history', 'recent'], queryFn: () => api.history({ limit: 5 }) })
const showTable = ref(false)

const pct = computed(() => (data.value?.progress.total ? Math.round((data.value.progress.solved / data.value.progress.total) * 100) : 0))
const pad2 = (n: number) => String(n).padStart(2, '0')

// ---- last 12 weeks: one column per week (Monday on top), ending with this week.
// Days after today are left empty. Shade steps follow heatLevel's fixed thresholds.
const HEAT = ['rgba(241,230,207,0.08)', 'rgba(200,120,78,0.35)', '#C8784E', '#F1E6CF']
const shade = (n: number) => HEAT[Math.min(3, heatLevel(n))]
const iso = (d: Date) => `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`
const weeks = computed(() => {
  if (!data.value) return []
  const byDate = new Map<string, HeatDay>(data.value.heatmap.map((d) => [d.date, d]))
  const today = new Date(data.value.today + 'T00:00:00')
  const start = new Date(today)
  start.setDate(today.getDate() - ((today.getDay() + 6) % 7) - 7 * 11) // Monday, 11 weeks back
  return Array.from({ length: 84 }, (_, i) => {
    const d = new Date(start)
    d.setDate(start.getDate() + i)
    const key = iso(d)
    const day = byDate.get(key)
    const future = d > today
    const label = d.toLocaleDateString(undefined, { weekday: 'short', month: 'short', day: 'numeric' })
    return { key, future, bg: future ? 'transparent' : shade(day?.submissions ?? 0),
      title: future ? '' : `${label}: ${day?.submissions ?? 0} runs/submits, ${day?.solved ?? 0} solved` }
  })
})
const activeIn12 = computed(() => weeks.value.filter((w) => !w.future && w.bg !== HEAT[0]).length)

// ---- difficulty and concepts
const DIFFS = [['easy', 'Easy', '#F1E6CF'], ['medium', 'Medium', '#C8784E'], ['hard', 'Hard', '#C8784E']] as const
const w = (a: number, b: number) => (b ? Math.round((a / b) * 100) : 0) + '%'
/** Eight concepts: the ones you've touched first (roadmap order), then the next ones up. */
const concepts = computed<ConceptOverview[]>(() => {
  const all = [...(data.value?.concepts ?? [])].sort((a, b) => a.order - b.order)
  const touched = all.filter((c) => c.attempts > 0 || c.solved_count > 0)
  const rest = all.filter((c) => !touched.includes(c))
  return [...touched, ...rest].slice(0, 8)
})

// ---- recent attempts (sessions, newest first)
const VERDICT: Record<string, string> = {
  passed: 'AC', wrong_answer: 'WA', runtime_error: 'RE', time_limit_exceeded: 'TLE', memory_limit_exceeded: 'MLE', internal_error: 'ERR',
}
function tag(h: HistoryItem) {
  if (h.kind === 'lld') return h.rubric_pct === null ? (h.status === 'in_progress' ? 'OPEN' : '—') : `${Math.round(h.rubric_pct * 100)}%`
  if (h.status === 'gave_up') return 'GAVE UP'
  if (h.status === 'solved') return 'AC'
  return h.last_verdict ? (VERDICT[h.last_verdict] ?? h.last_verdict.toUpperCase()) : 'OPEN'
}
const good = (h: HistoryItem) => tag(h) === 'AC' || (h.kind === 'lld' && (h.rubric_pct ?? 0) >= 0.7)

// ---- weekly charts (row 3)
const weekLabel = (s: string) => new Date(s + 'T00:00:00').toLocaleDateString(undefined, { month: 'short', day: 'numeric' })
const solvedPoints = computed(() => (data.value?.weekly ?? []).map((x) => ({ label: weekLabel(x.week_start), value: x.solved, detail: `week of ${weekLabel(x.week_start)}` })))
const minutePoints = computed(() => (data.value?.weekly ?? []).map((x) => ({ label: weekLabel(x.week_start), value: x.minutes, detail: `week of ${weekLabel(x.week_start)}` })))
</script>

<template>
  <div class="bento-page">
    <div class="bento-glow glow" aria-hidden="true"></div>
    <div class="bento-grid pgrid">
      <AppHeader />

      <GlassCard v-if="isLoading" tone="dark" class="span-3 msg"><p class="m mu">LOADING PROGRESS…</p></GlassCard>
      <GlassCard v-else-if="isError" tone="tint" class="span-3 msg"><p>Could not load progress: {{ (error as Error)?.message }}</p></GlassCard>

      <template v-else-if="data">
        <GlassCard tone="tint" class="solved">
          <p class="m mu" style="margin: 0">SOLVED</p>
          <div class="d big">{{ data.progress.solved }}<span style="font-size: 44px; opacity: 0.7">/{{ data.progress.total }}</span></div>
          <p class="m mu" style="margin: 0">{{ pct }}% OF THE SET</p>
        </GlassCard>

        <GlassCard tone="outline" class="ring">
          <AcceptanceRing :pct="data.acceptance.pct" :caption="`ACCEPTANCE · ${data.acceptance.submits} SUBMISSION${data.acceptance.submits === 1 ? '' : 'S'}`" />
        </GlassCard>

        <GlassCard tone="dark" class="heat">
          <div class="row">
            <p class="m mu" style="margin: 0">LAST 12 WEEKS</p>
            <p class="m mu" style="margin: 0" :title="`${data.streak.active_days} active days in the last year`">STREAK {{ pad2(data.streak.current) }} · BEST {{ pad2(data.streak.longest) }}</p>
          </div>
          <div class="cells" role="img" :aria-label="`Activity, last 12 weeks: active on ${activeIn12} days. Current streak ${data.streak.current} days, best ${data.streak.longest}.`">
            <span v-for="c in weeks" :key="c.key" :style="{ background: c.bg }" :title="c.title"></span>
          </div>
          <div class="m mu legend" aria-hidden="true">LESS
            <span v-for="c in HEAT" :key="c" :style="{ background: c }"></span>MORE</div>
        </GlassCard>

        <GlassCard tone="inner" class="diff">
          <p class="m mu" style="margin: 0">BY DIFFICULTY</p>
          <div v-for="[k, name, color] in DIFFS" :key="k">
            <div class="mrow"><span style="font-size: 13px; font-weight: 600">{{ name }}</span><span class="m mu">{{ data.progress.by_difficulty[k].solved }}/{{ data.progress.by_difficulty[k].total }}</span></div>
            <div class="bar-track" style="height: 10px" role="progressbar" :aria-label="`${name} solved`"
                 :aria-valuenow="data.progress.by_difficulty[k].solved" aria-valuemin="0" :aria-valuemax="data.progress.by_difficulty[k].total">
              <div class="bar-fill" :style="{ width: w(data.progress.by_difficulty[k].solved, data.progress.by_difficulty[k].total), background: color }"></div>
            </div>
          </div>
        </GlassCard>

        <GlassCard tone="outline" class="concepts">
          <div class="row" style="align-items: baseline">
            <h2 class="d" style="margin: 0; font-size: 40px">BY CONCEPT</h2>
            <RouterLink to="/roadmap" class="m more">ROADMAP →</RouterLink>
          </div>
          <div class="cgrid">
            <RouterLink v-for="c in concepts" :key="c.slug" :to="{ path: '/problems', query: { concept: c.slug } }" class="crow"
                        :title="`Score ${c.score === null ? '—' : Math.round(c.score)} · clean-day streak ${c.clean_day_streak}/3`">
              <div class="mrow"><span>{{ c.name }}<span v-if="c.mastered" class="sr-only"> (mastered)</span><span v-else-if="c.weak" class="weak"> · weak</span></span><span class="m lm">{{ c.solved_count }}/{{ c.problem_count }}</span></div>
              <div class="bar-track" style="height: 8px"><div class="bar-fill" :style="{ width: w(c.solved_count, c.problem_count) }"></div></div>
            </RouterLink>
          </div>
        </GlassCard>

        <GlassCard tone="dark" class="recent">
          <div class="row">
            <p class="m mu" style="margin: 0 0 4px">RECENT ATTEMPTS</p>
            <RouterLink to="/history" class="m more" style="margin: -10px 0 -8px">HISTORY →</RouterLink>
          </div>
          <p v-if="recent && !recent.items.length" class="mu" style="margin: 0; font-size: 13px">Nothing yet: your attempts show up here.</p>
          <RouterLink v-for="h in recent?.items ?? []" :key="`${h.kind}${h.id}`" :to="h.kind === 'lld' ? `/lld/${h.slug}` : `/problems/${h.slug}`" class="pill-row srow">
            <span aria-hidden="true" class="sdot" :style="{ background: good(h) ? '#F1E6CF' : '#C8784E' }"></span>
            <span class="stitle">{{ h.title }}</span>
            <span class="m" :style="{ color: good(h) ? '#F1E6CF' : '#C8784E' }">{{ tag(h) }}</span>
          </RouterLink>
        </GlassCard>

        <GlassCard tone="dark" class="weekly">
          <div class="row">
            <h2 class="d" style="margin: 0; font-size: 40px">WEEKLY</h2>
            <button type="button" class="m more btn-link" :aria-pressed="showTable" @click="showTable = !showTable">{{ showTable ? 'SHOW CHARTS' : 'SHOW AS TABLE' }}</button>
          </div>
          <div v-if="!showTable" class="two viz-root">
            <BarChart title="Problems solved per week" :points="solvedPoints" unit="solved" />
            <BarChart title="Minutes practised per week" :points="minutePoints" unit="min" />
          </div>
          <table v-else class="wtable">
            <thead><tr><th class="m mu">WEEK OF</th><th class="m mu">SOLVED</th><th class="m mu">MINUTES</th><th class="m mu">RUNS + SUBMITS</th></tr></thead>
            <tbody>
              <tr v-for="x in data.weekly" :key="x.week_start"><td>{{ weekLabel(x.week_start) }}</td><td>{{ x.solved }}</td><td>{{ x.minutes }}</td><td>{{ x.submissions }}</td></tr>
            </tbody>
          </table>
        </GlassCard>

        <GlassCard tone="inner" class="totals">
          <p class="m mu" style="margin: 0">TOTALS</p>
          <dl>
            <div><dt class="m mu">ATTEMPTED</dt><dd class="d">{{ data.progress.attempted }}</dd></div>
            <div><dt class="m mu">MASTERED</dt><dd class="d">{{ data.progress.mastered }}</dd></div>
            <div><dt class="m mu">ACTIVE DAYS</dt><dd class="d">{{ data.streak.active_days }}</dd></div>
          </dl>
          <template v-if="data.lists.some((l) => l.total > 0)">
            <p class="m mu" style="margin: 0">INTERVIEW LISTS</p>
            <div v-for="l in data.lists.filter((x) => x.total > 0)" :key="l.key">
              <div class="mrow"><span style="font-size: 13px; font-weight: 600">{{ l.name }}</span><span class="m mu">{{ l.solved }}/{{ l.total }}</span></div>
              <div class="bar-track" style="height: 8px"><div class="bar-fill" :style="{ width: w(l.solved, l.total) }"></div></div>
            </div>
          </template>
          <RouterLink to="/settings" class="m mu settings-link">AI SETTINGS →</RouterLink>
        </GlassCard>
      </template>
    </div>
  </div>
</template>

<style scoped>
.glow {
  background: radial-gradient(640px 520px at 30% 35%, rgba(109, 0, 26, 0.95), transparent 70%),
    radial-gradient(560px 460px at 85% 55%, rgba(109, 0, 26, 0.65), transparent 70%),
    radial-gradient(520px 320px at 60% 100%, rgba(241, 230, 207, 0.12), transparent 70%);
}
.pgrid {
  grid-template-rows: auto;
  grid-auto-rows: minmax(200px, auto);
}
.msg {
  padding: 24px;
}
.row {
  display: flex;
  justify-content: space-between;
  gap: 12px;
}
.solved {
  padding: 24px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}
.big {
  font-size: 104px;
}
.ring {
  padding: 24px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
}
.heat {
  grid-column: span 2;
  padding: 24px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 14px;
}
.cells {
  display: grid;
  grid-template-columns: repeat(12, minmax(0, 1fr));
  grid-template-rows: repeat(7, 14px);
  grid-auto-flow: column;
  gap: 5px;
}
.cells span {
  border-radius: 4px;
}
.legend {
  display: flex;
  align-items: center;
  gap: 6px;
  justify-content: flex-end;
}
.legend span {
  width: 12px;
  height: 12px;
  border-radius: 3px;
}
.diff {
  padding: 24px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.mrow {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 6px;
}
.concepts {
  grid-column: span 2;
  padding: 24px 26px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
/* Same box as the mockup's link (8px vertical padding); ::after grows the target to 44px. */
.more {
  color: #c8784e;
  padding: 8px 0;
  position: relative;
}
.more::after {
  content: '';
  position: absolute;
  inset: -8px 0;
}
.btn-link {
  border: 0;
  background: none;
  cursor: pointer;
}
.cgrid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px 24px;
}
.crow {
  display: block;
  font-size: 13px;
  font-weight: 600;
  border-radius: 8px;
}
.crow:focus-visible,
.more:focus-visible {
  outline: 2px solid #c8784e;
  outline-offset: 4px;
}
.weak {
  color: #c8784e;
}
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}
.recent {
  padding: 24px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.srow {
  gap: 10px;
  padding: 10px 16px;
  position: relative;
}
/* Drawn at the mockup's 40px; the 44px tap target reaches 2px into the 8px gaps. */
.srow::after {
  content: '';
  position: absolute;
  inset: -2px 0;
}
.sdot {
  width: 8px;
  height: 8px;
  border-radius: 999px;
  flex-shrink: 0;
}
.stitle {
  flex: 1;
  min-width: 0;
  font-size: 13px;
  font-weight: 500;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.weekly {
  grid-column: span 3;
  padding: 24px 26px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.two {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 24px;
}
.wtable {
  border-collapse: collapse;
  font-size: 13px;
}
.wtable th,
.wtable td {
  text-align: left;
  padding: 6px 10px;
  border-bottom: 1px solid rgba(241, 230, 207, 0.1);
}
.totals {
  padding: 24px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.totals dl {
  margin: 0;
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}
.totals dd {
  margin: 6px 0 0;
  font-size: 48px;
}
@media (max-width: 1100px) {
  .weekly {
    grid-column: span 2;
  }
}
@media (max-width: 700px) {
  .big {
    font-size: clamp(64px, 20vw, 104px);
  }
  .cgrid,
  .two {
    grid-template-columns: minmax(0, 1fr);
  }
}
.settings-link {
  margin-top: auto;
  padding: 12px 0;
  align-self: flex-start;
}
</style>
