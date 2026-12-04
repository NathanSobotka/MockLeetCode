<script setup lang="ts">
// Workspace: port of docs/design/bento/AppWorkspace.dc.html, plus the submission-result
// state (AppResult.dc.html, components/workspace/SubmissionResult.vue) shown after Submit.
// All existing behaviour is kept; see the notes beside each part.
import { VueMonacoEditor } from '@guolao/vue-monaco-editor'
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import { computed, nextTick, onBeforeUnmount, ref, toRef, watch } from 'vue'
import { ApiError, api } from '@/api/client'
import type { RunResult } from '@/api/types'
import AiPanel from '@/components/AiPanel.vue'
import GlassCard from '@/components/bento/GlassCard.vue'
import { BENTO_EDITOR_OPTIONS, BENTO_THEME, defineBentoTheme } from '@/components/bento/monacoTheme'
import MarkdownView from '@/components/MarkdownView.vue'
import ModeBanner from '@/components/workspace/ModeBanner.vue'
import SessionStrip from '@/components/workspace/SessionStrip.vue'
import SubmissionResult from '@/components/workspace/SubmissionResult.vue'
import TestsCard from '@/components/workspace/TestsCard.vue'
import { useWorkSession } from '@/composables/useWorkSession'
import { formatCustomInput, parseCustomInput } from '@/utils/customInput'
import { VERDICT_LABEL, problemNumber, show } from '@/utils/format'

const props = defineProps<{ slug: string }>()
const queryClient = useQueryClient()
const ws = useWorkSession(toRef(props, 'slug'))

// ---- Ask Claude card: tutor chat always; Need Help only once asked for in this attempt;
// the walkthrough only after Give Up.
const aiTab = ref<'chat' | 'help' | 'walk'>('chat')
const helpRevealed = ref(false)
const walkRevealed = ref(false)
const ai = ref<InstanceType<typeof AiPanel> | null>(null)
watch(() => ws.session.value?.id, () => {
  helpRevealed.value = false
  walkRevealed.value = false
  aiTab.value = 'chat'
})
function openHelp() {
  helpRevealed.value = true
  aiTab.value = 'help'
}
function openWalkthrough() {
  walkRevealed.value = true
  aiTab.value = 'walk'
  showResult.value = false
}

async function onFinish(outcome: 'solved' | 'gave_up', confidence?: number) {
  await ws.finish(outcome, confidence)
  if (ws.finished.value) {
    for (const k of ['problems', 'dashboard', 'progress', 'problem']) queryClient.invalidateQueries({ queryKey: [k] })
  }
}

const { data: problem, isLoading, isError, error } = useQuery({
  queryKey: ['problem', () => props.slug],
  queryFn: () => api.problem(props.slug),
})

// Databases problems are written in SQL; the server says which language each problem uses.
const language = computed(() => problem.value?.language ?? (problem.value?.kind === 'sql' ? 'sql' : 'python'))
const code = ref('')
const starred = ref(false)
const useCustom = ref(false)
const customText = ref('')
const customError = ref<string | null>(null)

const running = ref<'run' | 'submit' | null>(null)
const result = ref<RunResult | null>(null)
const runError = ref<string | null>(null)
// After Submit the result view replaces the workspace until FIX CODE / BACK TO CODE.
const showResult = ref(false)

// ---- code drafts: localStorage first, then the last saved attempt, then starter
const draftKey = computed(() => `mocklc:draft:${props.slug}:${language.value}`)
const starter = computed(() => problem.value?.starter_code[language.value] ?? '')

watch(
  problem,
  (p) => {
    if (!p) return
    starred.value = p.progress.starred
    code.value = localStorage.getItem(draftKey.value) ?? p.progress.last_code ?? starter.value
    customText.value = formatCustomInput(p.visible_tests.slice(0, 1).map((t) => pick(t.input, paramNames.value)))
    result.value = null
    runError.value = null
    showResult.value = false
  },
  { immediate: true },
)

function pick(obj: Record<string, unknown>, keys: string[]) {
  return Object.fromEntries(keys.filter((k) => k in obj).map((k) => [k, obj[k]]))
}

let saveTimer: ReturnType<typeof setTimeout> | undefined
watch(code, (v) => {
  clearTimeout(saveTimer)
  saveTimer = setTimeout(() => {
    if (problem.value) localStorage.setItem(draftKey.value, v)
  }, 400)
})
onBeforeUnmount(() => clearTimeout(saveTimer))

// Reset and Give Up both ask for a second click within 3 s.
const confirmReset = ref(false)
function resetCode() {
  if (!confirmReset.value) {
    confirmReset.value = true
    setTimeout(() => (confirmReset.value = false), 3000)
    return
  }
  confirmReset.value = false
  code.value = starter.value
  localStorage.removeItem(draftKey.value)
}
const confirmGiveUp = ref(false)
const canGiveUp = computed(() => ws.session.value?.status === 'in_progress' && !ws.finishing.value)
function giveUp() {
  if (!confirmGiveUp.value) {
    confirmGiveUp.value = true
    setTimeout(() => (confirmGiveUp.value = false), 3000)
    return
  }
  confirmGiveUp.value = false
  onFinish('gave_up')
}

async function toggleStar() {
  starred.value = !starred.value
  try {
    await api.patchProgress(props.slug, { starred: starred.value })
    queryClient.invalidateQueries({ queryKey: ['problems'] })
  } catch {
    starred.value = !starred.value
  }
}

// ---- past attempts (load an older version of the code)
const attemptsOpen = ref(false)
const { data: subs } = useQuery({
  queryKey: ['submissions', () => props.slug],
  queryFn: () => api.submissions(props.slug),
  enabled: () => attemptsOpen.value,
})

// ---- run / submit
const paramNames = computed(() =>
  problem.value?.kind === 'class'
    ? ['operations', 'arguments']
    : (problem.value?.signature.params ?? []).map((p) => p.name),
)

async function go(mode: 'run' | 'submit') {
  if (!problem.value || running.value) return
  customError.value = null
  let custom: Record<string, unknown>[] = []
  if (mode === 'run' && useCustom.value) {
    const parsed = parseCustomInput(customText.value, paramNames.value)
    if (!parsed.ok) {
      customError.value = parsed.error
      return
    }
    custom = parsed.cases
  }
  if (ws.finished.value) await ws.restart() // new attempt after a finished one
  running.value = mode
  runError.value = null
  try {
    result.value =
      mode === 'run'
        ? await api.run(props.slug, code.value, language.value, custom)
        : await api.submit(props.slug, code.value, language.value)
    queryClient.invalidateQueries({ queryKey: ['submissions', props.slug] })
    if (mode === 'submit') {
      queryClient.invalidateQueries({ queryKey: ['problems'] })
      await ws.refresh()
      showResult.value = true
    }
  } catch (e) {
    result.value = null
    runError.value = e instanceof ApiError ? e.message : 'Could not reach the server. Is the backend running?'
  } finally {
    running.value = null
  }
}

async function askWhy(text: string) {
  showResult.value = false
  await nextTick()
  ai.value?.ask(text)
}

function onKey(e: KeyboardEvent) {
  if ((e.ctrlKey || e.metaKey) && e.key === "'") {
    e.preventDefault()
    go('run')
  } else if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
    e.preventDefault()
    go('submit')
  }
}
window.addEventListener('keydown', onKey)
onBeforeUnmount(() => window.removeEventListener('keydown', onKey))

// ---- header timer: active time only. The backend total arrives with each 30 s heartbeat;
// in between it ticks locally while the tab is visible and the attempt is open.
// A new attempt (different session id) starts from the backend's value; the same attempt
// never jumps backwards when a heartbeat reports slightly less than the local count.
const localSecs = ref(0)
let lastId: number | undefined
watch(() => ws.session.value?.active_seconds, (s) => {
  if (s !== undefined) localSecs.value = Math.max(s, ws.session.value?.id === lastId ? localSecs.value : 0)
  lastId = ws.session.value?.id
}, { immediate: true })
const ticker = setInterval(() => {
  if (document.visibilityState === 'visible' && ws.session.value?.status === 'in_progress') localSecs.value++
}, 1000)
onBeforeUnmount(() => clearInterval(ticker))
// Optional timer: the clock shows time since it was switched on (timer_from_seconds).
const timed = computed(() => !!ws.session.value?.timed)
const timer = computed(() => {
  const total = ws.finished.value ? (ws.session.value?.active_seconds ?? localSecs.value) : localSecs.value
  const s = Math.max(0, total - (ws.session.value?.timer_from_seconds ?? 0))
  const pad = (n: number) => String(n).padStart(2, '0')
  return s >= 3600 ? `${Math.floor(s / 3600)}:${pad(Math.floor(s / 60) % 60)}:${pad(s % 60)}` : `${pad(Math.floor(s / 60))}:${pad(s % 60)}`
})

// ---- description card helpers
function lines(input: Record<string, unknown>) {
  return paramNames.value.filter((k) => k in input).map((k) => `${k} = ${show(input[k])}`)
}
const constraints = computed(() => (problem.value?.constraints_md ?? '').split('\n')
  .map((l) => l.replace(/^\s*[-*]\s*/, '').replace(/`/g, '').trim()).filter(Boolean))
const failingInput = computed(() => {
  const r = result.value
  const c = r?.cases.find((x) => x.status !== 'passed' && x.status !== 'not_run') ?? r?.failing_case ?? null
  if (!c) return null
  const keys = paramNames.value.filter((k) => k in c.input)
  return keys.length === 1 ? show(c.input[keys[0]]) : keys.map((k) => `${k}=${show(c.input[k])}`).join(', ')
})
</script>

<template>
  <div v-if="isLoading" class="bento-page ws-page"><p class="m mu" style="padding: 24px">LOADING PROBLEM…</p></div>
  <div v-else-if="isError" class="bento-page ws-page">
    <div class="bento-grid">
      <GlassCard tone="tint" style="grid-column: span 2; padding: 24px; display: flex; flex-direction: column; gap: 12px">
        <p class="m mu" style="margin: 0">COULD NOT LOAD THIS PROBLEM</p>
        <p style="margin: 0">{{ (error as Error)?.message }}</p>
        <RouterLink to="/problems" class="btn-primary btn-sm" style="align-self: flex-start">Back to problems</RouterLink>
      </GlassCard>
    </div>
  </div>

  <SubmissionResult
    v-else-if="problem && showResult && result && result.mode === 'submit'"
    :problem="problem"
    :result="result"
    :session="ws.session.value"
    :finished="ws.finished.value"
    :finishing="ws.finishing.value"
    :session-error="ws.error.value"
    @fix="showResult = false"
    @ask-why="askWhy"
    @finish="onFinish"
    @restart="ws.restart(); showResult = false"
    @walkthrough="openWalkthrough"
  />

  <div v-else-if="problem" class="bento-page ws-page">
    <div class="bento-glow glow" aria-hidden="true"></div>
    <div class="wgrid">
      <GlassCard tone="dark" as="div" class="whead">
        <RouterLink to="/problems" class="back" aria-label="Back to problems">←</RouterLink>
        <span class="m mu">{{ problemNumber(problem.number) }}</span>
        <h1 class="d wtitle">{{ problem.title.toUpperCase() }}</h1>
        <span class="m dtag">{{ problem.difficulty.toUpperCase() }}</span>
        <span v-if="timed" class="m mu timer" title="Timed attempt: active time only (counts while this tab is visible)">⏱ {{ timer }}</span>
        <button v-else-if="ws.session.value && !ws.finished.value" type="button" class="m timer-btn"
                title="Time this attempt from now on. Time over the target then adds to the struggle score."
                @click="ws.startTimer()">⏱ START TIMER</button>
        <button v-if="result?.mode === 'submit'" type="button" class="btn-secondary btn-sm" @click="showResult = true">Result</button>
        <button type="button" class="btn-secondary btn-sm" :disabled="!!running" title="Run the visible tests (Ctrl+')" @click="go('run')">
          {{ running === 'run' ? 'Running…' : 'Run' }}
        </button>
        <button type="button" class="btn-primary btn-sm submit" :disabled="!!running" title="Run every test (Ctrl+Enter)" @click="go('submit')">
          {{ running === 'submit' ? 'Submitting…' : 'Submit' }}
        </button>
      </GlassCard>

      <GlassCard tone="dark" class="desc">
        <div class="tags">
          <span v-for="c in problem.concepts" :key="c.slug" class="m tag">{{ c.name.toUpperCase() }}</span>
          <button type="button" class="m tag tagbtn" :aria-pressed="starred" :title="starred ? 'Unstar' : 'Star'" @click="toggleStar">
            {{ starred ? '★ STARRED' : '☆ STAR' }}
          </button>
          <a v-if="problem.leetcode_url" :href="problem.leetcode_url" target="_blank" rel="noopener noreferrer" class="m tag tagbtn">
            LC #{{ problem.leetcode_number }} ↗
          </a>
        </div>
        <ModeBanner :problem="problem" />
        <MarkdownView :source="problem.description_md" class="statement" />
        <div v-for="(ex, i) in problem.examples" :key="i" class="gi example">
          <p class="m mu" style="margin: 0 0 8px">EXAMPLE{{ problem.examples.length > 1 ? ` ${i + 1}` : '' }}</p>
          <p class="m exv"><template v-for="l in lines(ex.input)" :key="l">{{ l }}<br /></template>→ {{ show(ex.output) }}</p>
          <p v-if="ex.explanation" class="mu exx">{{ ex.explanation }}</p>
        </div>
        <div v-if="constraints.length">
          <p class="m mu" style="margin: 0 0 8px">CONSTRAINTS</p>
          <p class="m exv"><template v-for="c in constraints" :key="c">{{ c }}<br /></template></p>
        </div>
        <p class="m mu" style="margin: 0">
          RUN CHECKS {{ problem.visible_tests.length }} VISIBLE TESTS · SUBMIT ADDS {{ problem.hidden_test_count }} HIDDEN ·
          {{ problem.time_limit_ms }} MS PER TEST
        </p>
        <div>
          <button type="button" class="m link-btn" :aria-expanded="attemptsOpen" @click="attemptsOpen = !attemptsOpen">
            PAST ATTEMPTS {{ attemptsOpen ? '−' : '+' }}
          </button>
          <div v-if="attemptsOpen" class="attempts">
            <p v-if="!subs?.length" class="mu" style="margin: 0; font-size: 13px">No attempts yet.</p>
            <div v-for="s in subs ?? []" :key="s.id" class="pill-row att">
              <span class="m mu">{{ s.mode === 'run' ? 'RUN' : 'SUB' }}</span>
              <span class="atv" :style="{ color: s.verdict === 'passed' ? '#F1E6CF' : '#C8784E' }">{{ VERDICT_LABEL[s.verdict] }} · {{ s.passed }}/{{ s.total }}</span>
              <button type="button" class="m link-btn" :title="new Date(s.created_at).toLocaleString()" @click="code = s.code">LOAD</button>
            </div>
          </div>
        </div>
      </GlassCard>

      <GlassCard tone="dark" class="editor-card">
        <div class="tabbar">
          <span class="m file">solution.py</span>
          <button type="button" class="m link-btn" :class="{ warn: confirmReset }" @click="resetCode">
            {{ confirmReset ? 'CLICK AGAIN TO RESET' : 'RESET' }}
          </button>
          <button type="button" class="m link-btn" :class="{ warn: confirmGiveUp }" :disabled="!canGiveUp"
                  title="Records the maximum struggle score and schedules a review tomorrow" @click="giveUp">
            {{ confirmGiveUp ? 'CLICK AGAIN TO GIVE UP' : 'GIVE UP' }}
          </button>
          <span class="m mu" style="margin-left: auto">PYTHON 3.12 · AUTOSAVED</span>
        </div>
        <div v-if="ws.finished.value || ws.session.value?.has_passing_submit || ws.error.value" class="strip-wrap">
          <SessionStrip :session="ws.session.value" :finished="ws.finished.value" :finishing="ws.finishing.value"
                        :error="ws.error.value" @finish="onFinish" @restart="ws.restart" @walkthrough="openWalkthrough" />
        </div>
        <div class="editor">
          <VueMonacoEditor v-model:value="code" :language="language" :theme="BENTO_THEME"
                           :options="{ ...BENTO_EDITOR_OPTIONS, tabSize: 4, automaticLayout: true }"
                           @before-mount="defineBentoTheme" />
        </div>
      </GlassCard>

      <GlassCard tone="outline" class="tests-card">
        <TestsCard v-model:custom-text="customText" v-model:use-custom="useCustom" :problem="problem" :result="result"
                   :running="running" :error="runError" :custom-error="customError" />
      </GlassCard>

      <GlassCard tone="tint" class="ask-card">
        <AiPanel ref="ai" v-model:tab="aiTab" :help-revealed="helpRevealed" :walk-revealed="walkRevealed"
                 :session-id="ws.session.value?.id ?? null" :code="code" :finished="!!ws.finished.value"
                 :help-level="ws.session.value?.max_help_level ?? 0" :failing-input="failingInput"
                 @open-help="openHelp" @level-changed="ws.refresh()" />
      </GlassCard>
    </div>
  </div>
</template>

<style scoped>
.ws-page {
  height: 100%;
  min-height: 0;
}
.glow {
  background: radial-gradient(640px 520px at 20% 30%, rgba(109, 0, 26, 0.9), transparent 70%),
    radial-gradient(560px 460px at 85% 60%, rgba(109, 0, 26, 0.6), transparent 70%),
    radial-gradient(520px 320px at 60% 100%, rgba(241, 230, 207, 0.1), transparent 70%);
}
.wgrid {
  position: relative;
  height: 100%;
  box-sizing: border-box;
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 2fr) minmax(0, 1fr);
  grid-template-rows: auto minmax(0, 1fr) minmax(0, 1fr);
  gap: 18px;
  padding: 24px;
}
.whead {
  grid-column: 1 / -1;
  padding: 12px 14px 12px 18px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
}
.back {
  width: 44px;
  height: 44px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.08);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
}
.wtitle {
  margin: 0;
  font-size: 30px;
}
.dtag {
  padding: 6px 12px;
  border-radius: 999px;
  background: rgba(200, 120, 78, 0.15);
  color: #c8784e;
}
.timer-btn {
  position: relative;
  padding: 6px 12px;
  border-radius: 999px;
  border: 1px solid rgba(241, 230, 207, 0.38);
  background: none;
  color: #f1e6cf;
  cursor: pointer;
}
.timer-btn::after {
  content: '';
  position: absolute;
  inset: -8px 0;
}
.timer-btn:focus-visible {
  outline: 2px solid #c8784e;
  outline-offset: 2px;
}
.timer {
  margin-left: auto;
}
.submit {
  padding: 0 24px;
}
.desc {
  grid-row: span 2;
  padding: 24px;
  overflow: auto;
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.tags {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}
.tag {
  padding: 6px 12px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.08);
}
.tagbtn {
  border: 0;
  color: rgba(241, 230, 207, 0.7);
  cursor: pointer;
  position: relative;
}
/* 44px hit area around the small pill, without changing its look. */
.tagbtn::after {
  content: '';
  position: absolute;
  inset: -7px 0;
}
.statement {
  font-size: 14px;
  line-height: 1.65;
}
.statement :deep(p) {
  margin: 0 0 10px;
}
.statement :deep(p:last-child) {
  margin-bottom: 0;
}
.statement :deep(code) {
  font-family: 'JetBrains Mono', monospace;
  font-size: 12px;
  background: rgba(241, 230, 207, 0.1);
  padding: 1px 5px;
  border-radius: 6px;
}
.example {
  padding: 16px;
  border-radius: 20px;
}
.exv {
  margin: 0;
  font-size: 12px;
  line-height: 1.8;
  overflow-wrap: anywhere;
}
.exx {
  margin: 8px 0 0;
  font-size: 13px;
  line-height: 1.55;
}
.link-btn {
  min-height: 44px;
  padding: 0 4px;
  border: 0;
  background: transparent;
  color: #f1e6cf;
  cursor: pointer;
}
.link-btn.warn {
  color: #c8784e;
}
.link-btn:disabled {
  opacity: 0.4;
  cursor: default;
}
.link-btn:focus-visible,
.back:focus-visible,
.tagbtn:focus-visible {
  outline: 2px solid #c8784e;
  outline-offset: 2px;
}
.attempts {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.att {
  padding: 0 8px 0 16px;
  gap: 10px;
}
.atv {
  flex: 1;
  font-size: 13px;
  font-weight: 600;
}
.editor-card {
  grid-row: span 2;
  padding: 0;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}
.tabbar {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 14px 20px;
  border-bottom: 1px solid rgba(241, 230, 207, 0.1);
}
.tabbar .link-btn {
  min-height: 24px;
  padding: 0 4px;
  position: relative;
}
.tabbar .link-btn::after {
  content: '';
  position: absolute;
  inset: -10px 0;
}
.file {
  padding: 6px 12px;
  border-radius: 999px;
  background: rgba(241, 230, 207, 0.12);
}
.strip-wrap {
  padding: 14px 20px;
  border-bottom: 1px solid rgba(241, 230, 207, 0.1);
}
/* Monaco has no left-padding option; this lines its number column up with the mockup. */
.editor {
  flex: 1;
  min-height: 0;
  padding-left: 16px;
}
.tests-card {
  padding: 22px;
  overflow: auto;
}
.ask-card {
  padding: 22px;
  display: flex;
  flex-direction: column;
  min-height: 0;
}
@media (max-width: 1100px) {
  .ws-page {
    height: auto;
    min-height: 100%;
  }
  .wgrid {
    height: auto;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    grid-template-rows: auto;
  }
  /* Stacked in reading order: problem, editor, then tests and Claude side by side. */
  .editor-card {
    grid-column: 1 / -1;
    grid-row: auto;
    height: 70vh;
  }
  .tabbar {
    flex-wrap: wrap;
  }
  .tabbar .link-btn {
    white-space: nowrap;
  }
  .desc {
    grid-row: auto;
    grid-column: 1 / -1;
    max-height: none;
  }
  .ask-card {
    min-height: 420px;
  }
}
@media (max-width: 700px) {
  .wgrid {
    grid-template-columns: minmax(0, 1fr);
  }
  .wgrid > * {
    grid-column: auto !important;
  }
}
</style>
