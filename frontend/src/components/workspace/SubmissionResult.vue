<script setup lang="ts">
// The submission-result state of the workspace (AppResult.dc.html). Shown after Submit;
// FIX CODE returns to the editor. On a failed submit the HINT card gives fixed advice per
// verdict (no AI call): ASK CLAUDE WHY sends the failing test to the tutor chat, which never
// affects the score. On an accepted submit the verdict card closes the session (confidence)
// and the HINT card becomes the AI code review.
import { useQuery } from '@tanstack/vue-query'
import { computed, ref, watch } from 'vue'
import { api } from '@/api/client'
import type { FinishResult, ProblemDetail, RunResult, WorkSessionInfo, Quality } from '@/api/types'
import GlassCard from '@/components/bento/GlassCard.vue'
import ReviewPanel from '@/components/ReviewPanel.vue'
import QualityCard from './QualityCard.vue'
import { VERDICT_LABEL, problemNumber, show } from '@/utils/format'
import SessionStrip from './SessionStrip.vue'

const props = defineProps<{
  problem: ProblemDetail
  result: RunResult
  session: WorkSessionInfo | null
  finished: FinishResult | null
  finishing: boolean
  sessionError: string | null
}>()
const emit = defineEmits<{
  fix: []
  askWhy: [text: string]
  finish: [outcome: 'solved' | 'gave_up', confidence?: number]
  restart: []
  walkthrough: []
}>()
// Debug/refactor/pattern score: from the Submit, then updated by the rubric review.
const reviewedQuality = ref<Quality | null>(null)
watch(() => props.result.submission_id, () => (reviewedQuality.value = null))
const quality = computed(() => reviewedQuality.value ?? props.result.quality ?? null)

const { data: subs } = useQuery({
  queryKey: ['submissions', () => props.problem.slug],
  queryFn: () => api.submissions(props.problem.slug),
})
// Submits only, oldest first, numbered #1, #2, ...
const submits = computed(() => [...(subs.value ?? [])].filter((s) => s.mode === 'submit')
  .sort((a, b) => a.created_at.localeCompare(b.created_at)).map((s, i) => ({ ...s, n: i + 1 })))
const me = computed(() => submits.value.find((s) => s.id === props.result.submission_id))
const hhmm = (iso: string) => new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: false })
const headRight = computed(() => (me.value ? `SUBMISSION #${me.value.n} · ${hhmm(me.value.created_at)}` : 'SUBMISSION'))

const passed = computed(() => props.result.verdict === 'passed')
const TITLE: Record<string, [string, string]> = {
  passed: ['ACCEPTED.', ''], wrong_answer: ['WRONG', 'ANSWER.'], runtime_error: ['RUNTIME', 'ERROR.'],
  time_limit_exceeded: ['TIME', 'LIMIT.'], memory_limit_exceeded: ['MEMORY', 'LIMIT.'], internal_error: ['SANDBOX', 'ERROR.'],
}
const title = computed(() => TITLE[props.result.verdict] ?? [VERDICT_LABEL[props.result.verdict].toUpperCase() + '.', ''])
const SENTENCE: Record<string, string> = {
  wrong_answer: 'The first failing test is below: compare your output with the expected one.',
  runtime_error: 'Your code raised an error; the message is below.',
  time_limit_exceeded: 'A test ran past the time limit: the answer may be right but too slow.',
  memory_limit_exceeded: 'A test used more memory than allowed.',
  internal_error: "The sandbox failed, not your code. Try submitting again.",
}
const summary = computed(() => {
  const r = props.result
  if (passed.value) return `All ${r.total} tests passed${r.runtime_ms !== null ? ` in ${Math.round(r.runtime_ms)} ms` : ''}.`
  return `${r.passed} of ${r.total} tests passed. ${SENTENCE[r.verdict] ?? ''}`.trim()
})

// One dot per test. The API reports how many passed and the first failure, not every
// hidden test's outcome, so the dots show the proportion: passes first, then failures.
const dots = computed(() => Array.from({ length: props.result.total }, (_, i) => i < props.result.passed ? 'rgba(241,230,207,0.75)' : '#C8784E'))

const f = computed(() => props.result.failing_case)
const failLabel = computed(() => {
  const c = f.value
  if (!c) return 'FAILING CASE'
  return `FAILING CASE · ${c.hidden ? 'HIDDEN' : 'VISIBLE'} TEST ${c.index + 1}`
})
const params = computed(() => props.problem.kind === 'class' ? ['operations', 'arguments'] : (props.problem.signature.params ?? []).map((p) => p.name))
function compact(input: Record<string, unknown>) {
  const keys = params.value.filter((k) => k in input)
  return keys.length === 1 ? show(input[keys[0]]) : keys.map((k) => `${k}=${show(input[k])}`).join(' · ')
}
const lastErrorLine = computed(() => (f.value?.error ?? '').trim().split('\n').filter(Boolean).at(-1) ?? '')
const HINT: Record<string, string> = {
  wrong_answer: 'Trace this input by hand next to your code and compare each step with the expected output. Want it explained? Ask Claude why: it sees your code and this test, but won\'t hand over the answer.',
  runtime_error: 'Read the last line of the error first: it names what went wrong. Then check which input made it happen.',
  time_limit_exceeded: 'Compare your approach\'s complexity with the constraints. A nested loop over a large input is the usual cause.',
  memory_limit_exceeded: 'Something grows with the input faster than it should: look for large lists, copies or deep recursion.',
  internal_error: 'Nothing to fix in your code: the sandbox had a problem. Submitting again usually works.',
}
const badge = computed(() => {
  if (props.result.verdict === 'runtime_error' && lastErrorLine.value) return lastErrorLine.value
  if (f.value) return `${f.value.hidden ? 'hidden' : 'visible'} test ${f.value.index + 1} · ${compact(f.value.input)}`
  return ''
})
const whyText = computed(() => (f.value ? `Why does my code fail on ${compact(f.value.input)}?` : 'Why did my submission fail?'))

function ago(iso: string) {
  const mins = Math.floor((Date.now() - new Date(iso).getTime()) / 60000)
  if (mins < 1) return 'NOW'
  if (mins < 60) return `${mins} MIN AGO`
  if (mins < 24 * 60) return `${Math.floor(mins / 60)} H AGO`
  if (mins < 48 * 60) return 'YESTERDAY'
  return new Date(iso).toLocaleDateString(undefined, { month: 'short', day: 'numeric' }).toUpperCase()
}
const history = computed(() => [...submits.value].reverse().slice(0, 4).map((s) => ({
  n: s.n,
  v: s.verdict === 'passed' ? `Accepted · ${s.passed}/${s.total}` : s.verdict === 'wrong_answer' ? `Wrong answer · ${s.passed}/${s.total}` : VERDICT_LABEL[s.verdict],
  c: s.verdict === 'passed' ? '#F1E6CF' : '#C8784E',
  t: ago(s.created_at),
})))
</script>

<template>
  <div class="bento-page result-page">
    <div class="bento-glow glow" aria-hidden="true"></div>
    <div class="bento-grid rgrid">
      <GlassCard tone="dark" as="div" class="whead">
        <button type="button" class="back" aria-label="Back to the code" @click="emit('fix')">←</button>
        <span class="m mu">{{ problemNumber(problem.number) }}</span>
        <span class="d" style="font-size: 30px">{{ problem.title.toUpperCase() }}</span>
        <span class="m mu" style="margin-left: auto">{{ headRight }}</span>
      </GlassCard>

      <GlassCard tone="tint" class="verdict">
        <p class="m mu" style="margin: 0">VERDICT</p>
        <div>
          <h1 class="d vtitle">{{ title[0] }}<template v-if="title[1]"><br />{{ title[1] }}</template></h1>
          <p class="mu vsum">{{ summary }}</p>
        </div>
        <SessionStrip v-if="passed" :session="session" :finished="finished" :finishing="finishing" :error="sessionError"
                      @finish="(o, c) => emit('finish', o, c)" @restart="emit('restart')" @walkthrough="emit('walkthrough')" />
        <div class="vbtns">
          <button type="button" class="btn-primary" @click="emit('fix')">{{ passed ? 'Back to code' : 'Fix code' }}</button>
          <button v-if="!passed && result.verdict !== 'internal_error'" type="button" class="btn-secondary dim" @click="emit('askWhy', whyText)">Ask Claude why</button>
        </div>
      </GlassCard>

      <GlassCard tone="outline" class="stat">
        <p class="m lm" style="margin: 0">TESTS PASSED</p>
        <div class="d big">{{ result.passed }}<span style="font-size: 40px; opacity: 0.6">/{{ result.total }}</span></div>
        <div class="dots" role="img" :aria-label="`${result.passed} of ${result.total} tests passed`">
          <span v-for="(c, i) in dots" :key="i" :style="{ background: c }"></span>
        </div>
      </GlassCard>

      <GlassCard tone="inner" class="stat">
        <p class="m mu" style="margin: 0">RUNTIME</p>
        <div class="d big">{{ result.runtime_ms === null ? '—' : Math.round(result.runtime_ms) }}<span style="font-size: 40px; opacity: 0.7">MS</span></div>
        <p class="m mu" style="margin: 0">LIMIT {{ problem.time_limit_ms }} MS PER TEST</p>
      </GlassCard>

      <GlassCard tone="dark" class="wide case">
        <template v-if="f">
          <p class="m mu" style="margin: 0">{{ failLabel }}</p>
          <div class="boxes">
            <div class="gi box"><p class="m mu" style="margin: 0 0 8px">INPUT</p><div class="m bval">{{ compact(f.input) }}</div></div>
            <div class="gi box"><p class="m mu" style="margin: 0 0 8px">EXPECTED</p><div class="m bval">{{ show(f.expected) }}</div></div>
            <div class="box bad">
              <p class="m" style="margin: 0 0 8px; color: #c8784e">{{ result.verdict === 'wrong_answer' ? 'YOUR OUTPUT' : VERDICT_LABEL[result.verdict].toUpperCase() }}</p>
              <div class="m bval" style="color: #c8784e">{{ result.verdict === 'wrong_answer' ? show(f.actual) : (lastErrorLine || '—') }}</div>
            </div>
          </div>
        </template>
        <template v-else>
          <p class="m mu" style="margin: 0">{{ passed ? 'EVERY TEST PASSED' : 'NO FAILING CASE TO SHOW' }}</p>
          <p class="mu" style="margin: 0; font-size: 14px; line-height: 1.6">
            {{ passed ? `${result.total} visible and hidden tests, including edge cases and the largest inputs.` : result.message }}
          </p>
        </template>
      </GlassCard>

      <GlassCard v-if="quality" tone="inner" class="wide qcard">
        <QualityCard :quality="quality" />
      </GlassCard>

      <GlassCard tone="outline" class="wide hint">
        <template v-if="passed">
          <h2 class="d" style="margin: 0; font-size: 36px">CODE REVIEW</h2>
          <ReviewPanel :submission-id="result.submission_id" @quality="(q) => (reviewedQuality = q)" />
        </template>
        <template v-else>
          <h2 class="d" style="margin: 0; font-size: 36px">HINT</h2>
          <p style="margin: 0; font-size: 14px; line-height: 1.65">{{ HINT[result.verdict] }}</p>
          <div v-if="badge" class="m badge">{{ badge }}</div>
        </template>
      </GlassCard>

      <GlassCard tone="dark" class="wide past">
        <p class="m mu" style="margin: 0 0 4px">PAST SUBMISSIONS</p>
        <div v-for="h in history" :key="h.n" class="pill-row">
          <span class="m mu" style="width: 26px">#{{ h.n }}</span>
          <span style="flex: 1; font-size: 14px; font-weight: 600" :style="{ color: h.c }">{{ h.v }}</span>
          <span class="m mu">{{ h.t }}</span>
        </div>
      </GlassCard>
    </div>
  </div>
</template>

<style scoped>
.glow {
  background: radial-gradient(700px 560px at 22% 35%, rgba(109, 0, 26, 1), transparent 70%),
    radial-gradient(560px 460px at 82% 50%, rgba(109, 0, 26, 0.6), transparent 70%),
    radial-gradient(520px 320px at 70% 100%, rgba(241, 230, 207, 0.12), transparent 70%);
}
.rgrid {
  grid-template-rows: auto;
  grid-auto-rows: minmax(180px, auto);
}
.whead {
  grid-column: 1 / -1;
  padding: 12px 14px 12px 18px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
  min-height: 0;
}
.back {
  width: 44px;
  height: 44px;
  padding: 0;
  border: 0;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.08);
  color: #f1e6cf;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  cursor: pointer;
}
.back:focus-visible {
  outline: 2px solid #c8784e;
  outline-offset: 2px;
}
.verdict {
  grid-column: span 2;
  grid-row: span 2;
  padding: 32px 34px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 24px;
}
.vtitle {
  margin: 0 0 18px;
  font-size: 132px;
}
.vsum {
  margin: 0;
  max-width: 420px;
  font-size: 15px;
  line-height: 1.6;
}
.vbtns {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}
.dim {
  padding: 0 24px;
  background: rgba(0, 0, 0, 0.3);
}
.stat {
  padding: 24px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}
.big {
  font-size: 96px;
}
.dots {
  display: flex;
  gap: 4px;
}
.dots span {
  flex: 1;
  height: 8px;
  border-radius: 999px;
}
.wide {
  grid-column: span 2;
  padding: 24px 26px;
  display: flex;
  flex-direction: column;
}
.case {
  gap: 12px;
}
.boxes {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}
.box {
  padding: 16px;
  border-radius: 20px;
  min-width: 0;
}
.bad {
  background: rgba(200, 120, 78, 0.14);
  border: 1px solid rgba(200, 120, 78, 0.4);
}
.bval {
  font-size: 16px;
  overflow-wrap: anywhere;
}
.qcard {
  padding: 26px 30px;
}
.hint {
  gap: 10px;
}
.badge {
  align-self: flex-start;
  max-width: 100%;
  padding: 10px 16px;
  border-radius: 999px;
  background: rgba(200, 120, 78, 0.15);
  color: #c8784e;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.past {
  gap: 8px;
}
@media (max-width: 700px) {
  .vtitle {
    font-size: clamp(64px, 14vw, 132px);
  }
  .big {
    font-size: clamp(64px, 18vw, 104px);
  }
  .boxes {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
