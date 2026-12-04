<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import { computed } from 'vue'
import { api } from '@/api/client'
import type { Verdict } from '@/api/types'
import { VERDICT_LABEL, show, showInput } from '@/utils/format'
import RubricView from '@/components/RubricView.vue'

/** One problem attempt: every Run/Submit with its code, verdict, failing test and
 * the stored code review. Shows reviews that already exist; it never asks the
 * AI for a new one (browsing history shouldn't cost API credits). */
const props = defineProps<{ sessionId: number }>()
const { data, isLoading, error } = useQuery({
  queryKey: computed(() => ['history-session', props.sessionId]),
  queryFn: () => api.historySession(props.sessionId),
})

const CONF = ['Confident', 'Unsure', 'Not confident']
const fmtTime = (iso: string) => new Date(iso).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })
const label = (v: string) => VERDICT_LABEL[v as Verdict] ?? v
</script>

<template>
  <div class="attempt">
    <div v-if="isLoading" class="muted small">Loading attempt…</div>
    <div v-else-if="error" class="error-box small">{{ (error as Error).message }}</div>
    <template v-else-if="data">
      <div class="facts small">
        <span>Failed submits <b>{{ data.failed_submissions }}</b></span>
        <span>Help level <b>{{ data.max_help_level }}</b></span>
        <span v-if="data.confidence != null">Confidence <b>{{ CONF[data.confidence] }}</b></span>
        <span v-if="data.scheduled">Next review set to <b>{{ data.scheduled.interval_days }} days</b></span>
        <RouterLink :to="`/problems/${data.problem.slug}`">Open problem →</RouterLink>
      </div>
      <p v-if="!data.submissions.length" class="muted small">No code was run in this attempt.</p>
      <details v-for="s in data.submissions" :key="s.id" class="sub" :open="s === data.submissions[data.submissions.length - 1]">
        <summary>
          <span class="mode">{{ s.mode === 'submit' ? 'Submit' : 'Run' }}</span>
          <span :class="s.verdict === 'passed' ? 'ok' : 'bad'">{{ label(s.verdict) }}</span>
          <span class="muted">{{ s.passed }}/{{ s.total }} tests</span>
          <span v-if="s.runtime_ms != null" class="muted">{{ Math.round(s.runtime_ms) }} ms</span>
          <span class="muted">{{ fmtTime(s.created_at) }}</span>
          <span v-if="s.review" class="badge-review">reviewed</span>
        </summary>
        <pre class="code"><code>{{ s.code }}</code></pre>
        <div v-if="s.failing_case" class="fail small">
          <div><b>Input</b> {{ showInput((s.failing_case.input as Record<string, unknown>) ?? {}) }}</div>
          <div v-if="'expected' in s.failing_case"><b>Expected</b> {{ show(s.failing_case.expected) }}</div>
          <div v-if="'actual' in s.failing_case"><b>Got</b> {{ show(s.failing_case.actual) }}</div>
          <div v-if="s.failing_case.error"><b>Error</b> {{ show(s.failing_case.error) }}</div>
        </div>
        <div v-if="s.review && s.review.kind === 'rubric'" class="review small">
          <RubricView :review="s.review" compact />
        </div>
        <div v-else-if="s.review" class="review small">
          <p><b>Review:</b> {{ s.review.summary }}</p>
          <p>
            Your complexity {{ s.review.complexity.your_time }} / {{ s.review.complexity.your_space }}, best
            {{ s.review.complexity.best_time }} / {{ s.review.complexity.best_space }} ({{ s.review.complexity.rating }})
          </p>
          <ul v-if="s.review.improvements.length">
            <li v-for="(i, k) in s.review.improvements" :key="k"><b>{{ i.area }}:</b> {{ i.issue }} {{ i.suggestion }}</li>
          </ul>
        </div>
      </details>
    </template>
  </div>
</template>

<style scoped>
.small {
  font-size: 12px;
}
.facts {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  margin-bottom: 8px;
}
.sub {
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 6px 10px;
  margin-bottom: 6px;
}
.sub summary {
  display: flex;
  gap: 10px;
  cursor: pointer;
  font-size: 13px;
}
.mode {
  font-weight: 600;
  width: 48px;
}
.ok {
  color: var(--pass);
}
.bad {
  color: var(--fail);
}
.badge-review {
  font-size: 11px;
  border: 1px solid var(--border);
  border-radius: 999px;
  padding: 0 6px;
}
.code {
  background: var(--bg);
  padding: 8px;
  border-radius: 6px;
  overflow: auto;
  font-size: 12px;
  max-height: 320px;
}
.fail {
  border-left: 2px solid var(--fail);
  padding-left: 8px;
  margin: 6px 0;
  font-family: ui-monospace, Consolas, monospace;
}
.review p {
  margin: 4px 0;
}
.review ul {
  margin: 4px 0;
  padding-left: 18px;
}
</style>
