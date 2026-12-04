<script setup lang="ts">
// The workspace TESTS card (AppWorkspace.dc.html): one pill row per test with a status
// dot, the input and the result. Before any run it lists the visible tests as "not run".
// Rows expand to show the full input / expected / output / error. Custom input (extra
// cases whose expected output comes from the reference solution) lives at the bottom.
import { computed, ref, watch } from 'vue'
import type { CaseResult, ProblemDetail, RunResult } from '@/api/types'
import { VERDICT_LABEL, show, showInput } from '@/utils/format'

const props = defineProps<{
  problem: ProblemDetail
  result: RunResult | null
  running: 'run' | 'submit' | null
  error: string | null
  customError: string | null
}>()
const customText = defineModel<string>('customText', { required: true })
const useCustom = defineModel<boolean>('useCustom', { required: true })

const SHORT: Record<string, string> = {
  passed: 'PASS', wrong_answer: 'FAIL', runtime_error: 'ERROR', time_limit_exceeded: 'TLE',
  memory_limit_exceeded: 'MLE', internal_error: 'ERR', not_run: '—',
}
const CREAM = '#F1E6CF'
const COPPER = '#C8784E'
const FAINT = 'rgba(241,230,207,0.5)'

const params = computed(() =>
  props.problem.kind === 'class' ? ['operations', 'arguments'] : (props.problem.signature.params ?? []).map((p) => p.name),
)
/** "[3,1,4,2,2,5]" for one parameter, "nums=[1,2] · k=3" for several (compact JSON). */
function compact(input: Record<string, unknown>): string {
  const keys = params.value.filter((k) => k in input)
  const one = (v: unknown) => JSON.stringify(v) ?? String(v)
  return keys.length === 1 ? one(input[keys[0]]) : keys.map((k) => `${k}=${one(input[k])}`).join(' · ')
}

type Row = { key: string; input: Record<string, unknown>; label: string; text: string; color: string; hollow: boolean; custom: boolean; c?: CaseResult }
const rows = computed<Row[]>(() => {
  const r = props.result
  if (r && r.cases.length) {
    return r.cases.map((c, i) => {
      const ok = c.status === 'passed'
      const notRun = c.status === 'not_run'
      return { key: `c${i}`, input: c.input, label: compact(c.input), text: SHORT[c.status] ?? c.status.toUpperCase(),
        color: ok ? CREAM : notRun ? FAINT : COPPER, hollow: notRun, custom: c.custom, c }
    })
  }
  return props.problem.visible_tests.map((t, i) => ({
    key: `v${i}`, input: t.input, label: compact(t.input), text: '—', color: FAINT, hollow: true, custom: false,
  }))
})
const headRight = computed(() => {
  if (props.running) return props.running === 'run' ? 'RUNNING…' : 'SUBMITTING…'
  const r = props.result
  if (!r) return 'NOT RUN YET'
  return `LAST ${r.mode === 'run' ? 'RUN' : 'SUBMIT'} ${r.passed}/${r.total}`
})

// Rows open on click to show input / output / expected / error. A new result closes them,
// so stale details never sit under fresh rows. (The FAIL row is copper, so it stands out.)
const open = ref<string | null>(null)
watch(() => props.result, () => { open.value = null })
const customOpen = ref(false)
watch(() => props.customError, (e) => { if (e) customOpen.value = true })
</script>

<template>
  <div class="tests">
    <div class="head">
      <h2 class="d" style="margin: 0; font-size: 32px">TESTS</h2>
      <span class="m lm" aria-live="polite">{{ headRight }}</span>
    </div>

    <p v-if="error" class="err">{{ error }}</p>
    <p v-else-if="result?.verdict === 'internal_error'" class="err">The sandbox failed, not your code: {{ result.message }}</p>

    <template v-for="row in rows" :key="row.key">
      <button type="button" class="pill-row trow" :aria-expanded="open === row.key"
              @click="open = open === row.key ? null : row.key">
        <span aria-hidden="true" class="dot" :style="row.hollow ? { border: '1.5px solid rgba(241,230,207,0.6)' } : { background: row.color }"></span>
        <span class="m tin"><span v-if="row.custom" class="mu">CUSTOM · </span>{{ row.label }}</span>
        <span class="m" :style="{ color: row.color }">{{ row.text }}</span>
      </button>
      <div v-if="open === row.key" class="gi detail">
        <p class="m mu lbl">INPUT</p>
        <pre class="m val">{{ showInput(row.input) }}</pre>
        <template v-if="row.c && row.c.status !== 'not_run' && row.c.status !== 'runtime_error'">
          <p class="m lbl" :style="{ color: row.c.status === 'passed' ? undefined : '#C8784E' }">YOUR OUTPUT</p>
          <pre class="m val" :style="{ color: row.c.status === 'passed' ? undefined : '#C8784E' }">{{ show(row.c.actual) }}</pre>
        </template>
        <template v-if="!row.c || !row.c.custom || row.c.expected !== null">
          <p class="m mu lbl">EXPECTED</p>
          <pre class="m val">{{ row.c ? show(row.c.expected) : show(problem.visible_tests[Number(row.key.slice(1))]?.expected) }}</pre>
        </template>
        <template v-if="row.c?.error">
          <p class="m lbl" style="color: #c8784e">{{ VERDICT_LABEL[row.c.status].toUpperCase() }}</p>
          <pre class="m val" style="color: #c8784e">{{ row.c.error }}</pre>
        </template>
        <template v-if="row.c?.stdout">
          <p class="m mu lbl">PRINTED</p>
          <pre class="m val">{{ row.c.stdout }}</pre>
        </template>
      </div>
    </template>

    <div class="custom">
      <button type="button" class="m link-btn" :aria-expanded="customOpen" aria-controls="custom-input"
              @click="customOpen = !customOpen">CUSTOM INPUT {{ customOpen ? '−' : '+' }}</button>
      <div v-if="customOpen" id="custom-input" class="custom-body">
        <label class="m mu check"><input v-model="useCustom" type="checkbox" /> INCLUDE WHEN I PRESS RUN</label>
        <textarea v-model="customText" rows="4" class="m area" spellcheck="false" :disabled="!useCustom"
                  aria-label="Custom input: one name = JSON value per line, blank line between cases" />
        <p class="m mu hint">ONE <span style="text-transform: none">name = JSON</span> PER LINE · BLANK LINE BETWEEN CASES</p>
        <p v-if="customError" class="err">{{ customError }}</p>
      </div>
    </div>
  </div>
</template>

<style scoped>
.tests {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.trow {
  width: 100%;
  gap: 10px;
  padding: 10px 16px;
  border: 0;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
  position: relative;
}
/* The row is drawn at the mockup's ~36px; this invisible layer makes the click/tap
   target 44px tall, reaching 4px into the 10px gaps above and below. */
.trow::after {
  content: '';
  position: absolute;
  inset: -4px 0;
}
.trow:focus-visible,
.link-btn:focus-visible {
  outline: 2px solid #c8784e;
  outline-offset: 2px;
}
.dot {
  width: 10px;
  height: 10px;
  border-radius: 999px;
  flex-shrink: 0;
  box-sizing: border-box;
}
.tin {
  flex: 1;
  min-width: 0;
  font-size: 12px;
  color: #f1e6cf;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.detail {
  border-radius: 20px;
  padding: 14px 16px;
  box-shadow: none;
}
.lbl {
  margin: 0 0 4px;
}
.val {
  margin: 0 0 10px;
  font-size: 12px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
  background: none;
  border: 0;
  padding: 0;
}
.err {
  margin: 0;
  font-size: 13px;
  color: #c8784e;
}
.custom {
  margin-top: auto;
  padding-top: 4px;
}
.link-btn {
  min-height: 44px;
  padding: 0 4px;
  border: 0;
  background: transparent;
  color: #f1e6cf;
  cursor: pointer;
}
.custom-body {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.check {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 44px;
}
.area {
  width: 100%;
  box-sizing: border-box;
  border-radius: 18px;
  border: 1px solid rgba(241, 230, 207, 0.16);
  background: rgba(0, 0, 0, 0.25);
  color: #f1e6cf;
  font-size: 12px;
  padding: 10px 14px;
  resize: vertical;
}
.hint {
  margin: 0;
  font-size: 10px;
}
</style>
