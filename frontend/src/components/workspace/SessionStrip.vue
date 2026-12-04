<script setup lang="ts">
// Closing a session: the confidence prompt after an accepted submit, then what was
// recorded (struggle score, next review, concept score changes). Same logic as the old
// SessionBar, restyled for the Bento result card and the editor card.
import { computed } from 'vue'
import type { FinishResult, WorkSessionInfo } from '@/api/types'

const props = defineProps<{
  session: WorkSessionInfo | null
  finished: FinishResult | null
  finishing: boolean
  error: string | null
}>()
const emit = defineEmits<{
  finish: [outcome: 'solved' | 'gave_up', confidence?: number]
  restart: []
  walkthrough: []
}>()

const canFinish = computed(() => props.session?.status === 'in_progress' && props.session.has_passing_submit)
const CONFIDENCE = [
  { v: 0, label: 'Confident', hint: 'I could do it again from scratch' },
  { v: 1, label: 'Unsure', hint: 'Got there, but shaky on parts' },
  { v: 2, label: 'Not confident', hint: 'Mostly luck or lots of help' },
]
function nextReview(iso: string) {
  return new Date(iso).toLocaleDateString(undefined, { weekday: 'short', month: 'short', day: 'numeric' }).toUpperCase()
}
function delta(prev: number | null, now: number | null) {
  if (now === null) return ''
  if (prev === null) return `${now.toFixed(0)}`
  const d = now - prev
  return `${prev.toFixed(0)} → ${now.toFixed(0)}` + (Math.abs(d) >= 0.5 ? ` (${d > 0 ? '+' : ''}${d.toFixed(0)})` : '')
}
</script>

<template>
  <div v-if="finished || canFinish || error" class="strip">
    <template v-if="finished">
      <p class="m mu" style="margin: 0">
        {{ finished.status === 'solved' ? 'SESSION RECORDED' : 'GAVE UP · RECORDED' }} · STRUGGLE {{ finished.struggle }}/100 ·
        NEXT REVIEW {{ nextReview(finished.next_review_at) }} (IN {{ finished.interval_days }} DAYS)
        <span v-if="finished.clean" style="color: #f1e6cf"> · ✓ CLEAN SOLVE</span>
      </p>
      <p v-if="finished.status === 'solved'" class="m mu" style="margin: 0">
        HELP {{ finished.breakdown.help }} · FAILED SUBMITS {{ finished.breakdown.failed }} ·
        OVERTIME {{ finished.breakdown.overtime }} · CONFIDENCE {{ finished.breakdown.confidence }}
      </p>
      <p class="concepts">
        <span v-for="c in finished.concepts" :key="c.slug">
          {{ c.name }}: {{ delta(c.previous_score, c.score) }}
          <b v-if="c.became_mastered" class="good">★ mastered</b>
          <b v-else-if="c.lost_mastery" class="warn">mastery lost</b>
          <b v-else-if="c.weak" class="warn">! weak</b>
        </span>
      </p>
      <p v-if="finished.variant_problem_slug" class="concepts">
        Also scheduled a related problem:
        <RouterLink :to="`/problems/${finished.variant_problem_slug}`" class="link">{{ finished.variant_problem_slug }}</RouterLink>
      </p>
      <div class="row">
        <button v-if="finished.status === 'gave_up'" type="button" class="btn-primary btn-sm"
                title="A coach takes you through the approach one step at a time" @click="emit('walkthrough')">
          Learn it step by step
        </button>
        <button type="button" class="btn-secondary btn-sm" @click="emit('restart')">Practice again</button>
      </div>
    </template>

    <template v-else-if="canFinish">
      <p class="m mu" style="margin: 0">ACCEPTED · HOW CONFIDENT ARE YOU?</p>
      <div class="row" role="group" aria-label="How confident are you?">
        <button v-for="c in CONFIDENCE" :key="c.v" type="button" class="btn-secondary btn-sm" :title="c.hint"
                :disabled="finishing" @click="emit('finish', 'solved', c.v)">{{ c.label }}</button>
      </div>
      <p class="m mu" style="margin: 0">THIS SETS WHEN THE PROBLEM COMES BACK FOR REVIEW.</p>
    </template>

    <p v-if="error" class="warn" style="margin: 0">{{ error }}</p>
  </div>
</template>

<style scoped>
.strip {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.concepts {
  margin: 0;
  font-size: 13px;
  line-height: 1.6;
  display: flex;
  flex-wrap: wrap;
  gap: 4px 14px;
}
.good {
  color: #f1e6cf;
}
.warn {
  color: #c8784e;
}
.link {
  text-decoration: underline;
}
</style>
