<script setup lang="ts">
import { keepPreviousData, useQuery } from '@tanstack/vue-query'
import { computed, ref, watch } from 'vue'
import { api } from '@/api/client'
import type { HistoryItem, Verdict } from '@/api/types'
import AppHeader from '@/components/bento/AppHeader.vue'
import GlassCard from '@/components/bento/GlassCard.vue'
import LineChart from '@/components/charts/LineChart.vue'
import LldAttempt from '@/components/history/LldAttempt.vue'
import ProblemAttempt from '@/components/history/ProblemAttempt.vue'
import { VERDICT_LABEL } from '@/utils/format'

/** Every attempt (problems and LLD interviews), newest first, with trend charts.
 * Click a row to expand its details; details load only when expanded.
 * No mockup exists for this page: it uses the Bento pieces (AppHeader, glass cards, mono
 * labels, pill controls) the same way the Progress page does. */
const PAGE = 25
const kind = ref<'' | 'problem' | 'lld'>('')
const status = ref('')
const page = ref(0)
const open = ref<string | null>(null)
watch([kind, status], () => {
  page.value = 0
  open.value = null
})

const { data, isLoading, error } = useQuery({
  queryKey: computed(() => ['history', kind.value, status.value, page.value]),
  queryFn: () =>
    api.history({ kind: kind.value || undefined, status: status.value || undefined, limit: PAGE, offset: page.value * PAGE }),
  placeholderData: keepPreviousData,
})
const { data: trends } = useQuery({ queryKey: ['history-trends'], queryFn: api.historyTrends })

const pages = computed(() => Math.max(1, Math.ceil((data.value?.total ?? 0) / PAGE)))
const key = (h: HistoryItem) => `${h.kind}:${h.id}`
function toggle(h: HistoryItem) {
  open.value = open.value === key(h) ? null : key(h)
}

const STATUS: Record<HistoryItem['status'], string> = {
  solved: 'Solved',
  gave_up: 'Gave up',
  in_progress: 'In progress',
  abandoned: 'Abandoned',
}
const shortDate = (iso: string) => new Date(iso).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })
const when = (iso: string) =>
  new Date(iso).toLocaleString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
const mins = (s: number) => (s < 60 ? '<1 min' : `${Math.round(s / 60)} min`)
function outcome(h: HistoryItem) {
  if (h.kind === 'lld') return h.rubric_pct != null ? `Rubric ${Math.round(h.rubric_pct * 100)}%` : '·'
  return h.last_verdict ? (VERDICT_LABEL[h.last_verdict as Verdict] ?? h.last_verdict) : 'No submit'
}

const strugglePoints = computed(() =>
  (trends.value?.struggle ?? []).map((p) => ({
    label: shortDate(p.at),
    value: p.struggle,
    detail: `${p.kind === 'lld' ? 'LLD: ' : ''}${p.title}`,
  })),
)
const conceptCharts = computed(() =>
  (trends.value?.concepts ?? []).map((c) => ({
    slug: c.slug,
    name: c.name,
    points: c.points.map((p) => ({ label: shortDate(p.at), value: Math.round(p.score) })),
  })),
)
</script>

<template>
  <div class="bento-page">
    <div class="bento-glow glow" aria-hidden="true"></div>
    <div class="bento-grid">
      <AppHeader />

      <GlassCard tone="tint" class="title-card">
        <p class="m mu" style="margin: 0">EVERY ATTEMPT, NEWEST FIRST</p>
        <h1 class="d">HISTORY.</h1>
        <p class="mu" style="margin: 0; font-size: 14px; line-height: 1.6">
          Open a row to see its code, verdicts, help and when it comes back for review.
        </p>
      </GlassCard>

      <GlassCard tone="dark" class="chart-card" aria-label="Struggle trend">
        <LineChart title="Struggle per attempt" subtitle="lower is better · 0-100" :points="strugglePoints" />
      </GlassCard>

      <GlassCard tone="outline" class="concepts-card" aria-label="Concept score trends">
        <div class="cap"><span class="m lm">CONCEPT SCORES</span><span class="m mu">HIGHER IS BETTER · MOST PRACTICED</span></div>
        <p v-if="!conceptCharts.length" class="mu small">Finish a few problems to see concept trends.</p>
        <div class="multiples">
          <LineChart v-for="c in conceptCharts" :key="c.slug" :title="c.name" :points="c.points" compact />
        </div>
      </GlassCard>

      <GlassCard tone="dark" class="list-card">
        <div class="filters">
          <h2 class="d" style="margin: 0; font-size: 40px">ATTEMPTS</h2>
          <label class="m mu">
            TYPE
            <select v-model="kind" class="pill-select">
              <option value="">All</option>
              <option value="problem">Problems</option>
              <option value="lld">LLD interviews</option>
            </select>
          </label>
          <label class="m mu">
            OUTCOME
            <select v-model="status" class="pill-select">
              <option value="">All</option>
              <option value="solved">Solved</option>
              <option value="gave_up">Gave up</option>
              <option value="in_progress">In progress</option>
            </select>
          </label>
          <span class="m mu" style="margin-left: auto">{{ data?.total ?? 0 }} ATTEMPTS</span>
        </div>

        <p v-if="isLoading" class="m mu">LOADING…</p>
        <p v-else-if="error" class="warn">{{ (error as Error).message }}</p>
        <p v-else-if="data && !data.items.length" class="mu">
          No attempts yet{{ kind || status ? ' for these filters' : '' }}. Solve or give up on a problem and it shows up here.
        </p>
        <div v-else-if="data" class="table-wrap">
          <table class="table">
            <thead>
              <tr>
                <th class="m mu when">WHEN</th>
                <th class="m mu">ITEM</th>
                <th class="m mu">OUTCOME</th>
                <th class="m mu result">RESULT</th>
                <th class="m mu num">STRUGGLE</th>
                <th class="m mu num">TIME</th>
                <th class="m mu num">HELP</th>
              </tr>
            </thead>
            <tbody>
              <template v-for="h in data.items" :key="key(h)">
                <tr class="row" :class="{ open: open === key(h) }" tabindex="0" :aria-expanded="open === key(h)" @click="toggle(h)" @keydown.enter.prevent="toggle(h)">
                  <td class="m mu when">{{ when(h.started_at).toUpperCase() }}</td>
                  <td class="item">
                    <span class="m kind" :title="h.kind === 'lld' ? 'LLD interview' : 'Coding problem'">{{ h.kind === 'lld' ? 'LLD' : 'CODE' }}</span>
                    <span class="title">{{ h.title }}</span>
                    <span class="m diff">{{ h.difficulty.toUpperCase() }}</span>
                    <span v-if="h.is_review" class="m review" title="This was a scheduled review">REVIEW</span>
                  </td>
                  <td :class="h.status">{{ STATUS[h.status] }}</td>
                  <td class="result">{{ outcome(h) }}</td>
                  <td class="m num">{{ h.struggle ?? '·' }}</td>
                  <td class="m num">{{ mins(h.active_seconds) }}</td>
                  <td class="m num">{{ h.max_help_level || '·' }}</td>
                </tr>
                <tr v-if="open === key(h)" class="detail-row">
                  <td colspan="7">
                    <ProblemAttempt v-if="h.kind === 'problem'" :session-id="h.id" />
                    <LldAttempt v-else :session-id="h.id" />
                  </td>
                </tr>
              </template>
            </tbody>
          </table>
        </div>

        <div v-if="pages > 1" class="pager">
          <button type="button" class="btn-secondary btn-sm" :disabled="page === 0" @click="page--">← Newer</button>
          <span class="m mu">PAGE {{ page + 1 }} OF {{ pages }}</span>
          <button type="button" class="btn-secondary btn-sm" :disabled="page >= pages - 1" @click="page++">Older →</button>
        </div>
      </GlassCard>
    </div>
  </div>
</template>

<style scoped>
.glow {
  background: radial-gradient(640px 520px at 20% 25%, rgba(109, 0, 26, 0.9), transparent 70%),
    radial-gradient(560px 460px at 85% 45%, rgba(109, 0, 26, 0.6), transparent 70%),
    radial-gradient(520px 320px at 50% 100%, rgba(241, 230, 207, 0.1), transparent 70%);
}
.title-card {
  padding: 28px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.title-card h1 {
  margin: 0;
  font-size: 88px;
}
.chart-card {
  padding: 22px 24px;
}
.concepts-card {
  grid-column: span 2;
  padding: 22px 24px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.cap {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}
.multiples {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: 10px;
}
.small {
  font-size: 13px;
  margin: 0;
}
.warn {
  color: #c8784e;
}
.list-card {
  grid-column: 1 / -1;
  padding: 24px 26px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.filters {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 18px;
}
.filters label {
  display: flex;
  align-items: center;
  gap: 8px;
}
.pill-select {
  height: 44px;
  padding: 0 16px;
  border-radius: 999px;
  border: 0;
  background: rgba(255, 255, 255, 0.08);
  color: #f1e6cf;
  font: 600 13px Inter, system-ui, sans-serif;
  cursor: pointer;
}
.pill-select option {
  background: #0a0a0b;
}
.pill-select:focus-visible {
  outline: 2px solid #c8784e;
  outline-offset: 2px;
}
.table-wrap {
  overflow-x: auto;
}
.table {
  width: 100%;
  border-collapse: separate;
  border-spacing: 0 6px;
}
.table th {
  text-align: left;
  padding: 0 14px 2px;
  font-weight: 400;
}
.table td {
  text-align: left;
  padding: 12px 14px;
  font-size: 13px;
  background: rgba(255, 255, 255, 0.06);
}
/* Each row reads as one pill: round the outer cells. */
.row td:first-child {
  border-radius: 999px 0 0 999px;
  padding-left: 20px;
}
.row td:last-child {
  border-radius: 0 999px 999px 0;
  padding-right: 20px;
}
.row {
  cursor: pointer;
}
.row:hover td,
.row.open td {
  background: rgba(241, 230, 207, 0.12);
}
.row:focus-visible {
  outline: 2px solid #c8784e;
  outline-offset: 2px;
}
.num {
  text-align: right !important;
  font-variant-numeric: tabular-nums;
}
.item {
  font-weight: 600;
}
.kind,
.diff,
.review {
  font-weight: 400;
  padding: 3px 8px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.08);
  margin-right: 6px;
}
.diff {
  margin: 0 0 0 8px;
  color: rgba(241, 230, 207, 0.7);
}
.review {
  margin: 0 0 0 6px;
  color: #c8784e;
  background: rgba(200, 120, 78, 0.15);
}
.solved {
  color: #f1e6cf;
  font-weight: 600;
}
.gave_up {
  color: #c8784e;
  font-weight: 600;
}
.detail-row td {
  background: rgba(0, 0, 0, 0.25);
  border-radius: 24px;
  padding: 16px 20px;
}
.pager {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: center;
}
@media (max-width: 700px) {
  .title-card h1 {
    font-size: 64px;
  }
  /* Phones: keep item, outcome and struggle; the rest is in the expanded row. */
  .when,
  .result,
  .table th.num:nth-last-child(-n + 2),
  .table td.num:nth-last-child(-n + 2) {
    display: none;
  }
  .row td:nth-child(5) {
    border-radius: 0 999px 999px 0;
  }
  .row td:nth-child(2) {
    border-radius: 999px 0 0 999px;
  }
}
</style>
