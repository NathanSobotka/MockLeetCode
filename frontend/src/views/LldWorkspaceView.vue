<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { ApiError, api } from '@/api/client'
import type { LldFinishResult, LldSessionState } from '@/api/types'
import GlassCard from '@/components/bento/GlassCard.vue'
import HelpPanel from '@/components/HelpPanel.vue'
import MarkdownView from '@/components/MarkdownView.vue'
import WalkthroughPanel from '@/components/WalkthroughPanel.vue'
import LldComposer from '@/components/lld/LldComposer.vue'
import LldResult from '@/components/lld/LldResult.vue'
import LldTranscript from '@/components/lld/LldTranscript.vue'
import StageStepper from '@/components/lld/StageStepper.vue'
import { useActiveTime } from '@/composables/useActiveTime'

/**
 * LLD mock interview (no mockup: laid out like the Bento code workspace).
 * Header: back, title, timer, Need Help / Give up / Finish.
 * Left card: the question, the stage stepper and (once reached) the new requirement.
 * Right: the interview chat with a text/code/diagram composer; Need Help as a
 * second tab once asked for; after Give Up, a Walkthrough tab.
 * Finish -> confidence -> the AI grades the transcript against the rubric.
 */
const props = defineProps<{ slug: string }>()

const session = ref<LldSessionState | null>(null)
const finishResult = ref<LldFinishResult | null>(null)
const loadError = ref<string | null>(null)
const error = ref<string | null>(null)
const busy = ref<null | 'send' | 'advance' | 'finish'>(null)
const pending = ref<string | null>(null)
const tab = ref<'interview' | 'help' | 'walk'>('interview')
const helpRevealed = ref(false)
const walkRevealed = ref(false)
const askConfidence = ref(false)
const confirmGiveUp = ref(false)
const scroller = ref<HTMLElement | null>(null)

const inProgress = computed(() => session.value?.status === 'in_progress')

async function scrollDown() {
  await nextTick()
  scroller.value?.scrollTo({ top: scroller.value.scrollHeight })
}

const timer = useActiveTime(
  () => (session.value && inProgress.value ? `/api/lld/sessions/${session.value.id}/heartbeat` : null),
  async (seconds) => {
    const s = session.value
    if (!s) return false
    try {
      const r = await api.lldHeartbeat(s.id, seconds)
      if (session.value?.id === s.id) session.value.active_seconds = r.active_seconds
      return true
    } catch {
      return false
    }
  },
)

async function open() {
  loadError.value = null
  error.value = null
  finishResult.value = null
  helpRevealed.value = false
  walkRevealed.value = false
  tab.value = 'interview'
  askConfidence.value = false
  try {
    session.value = await api.lldOpen(props.slug)
    timer.reset()
    scrollDown()
  } catch (e) {
    loadError.value = (e as Error).message
  }
}
watch(() => props.slug, open, { immediate: true })

function fail(e: unknown) {
  error.value = e instanceof ApiError ? e.message : 'Could not reach the server.'
}

async function send(body: { text: string; code?: string; diagram?: string }) {
  if (!session.value || busy.value) return false
  busy.value = 'send'
  error.value = null
  pending.value = body.text || (body.diagram ? '(diagram)' : '(code)')
  scrollDown()
  try {
    session.value = await api.lldSend(session.value.id, body)
    return true
  } catch (e) {
    fail(e)
    return false
  } finally {
    pending.value = null
    busy.value = null
    scrollDown()
  }
}

async function advance() {
  if (!session.value || busy.value) return
  busy.value = 'advance'
  error.value = null
  try {
    session.value = await api.lldAdvance(session.value.id)
  } catch (e) {
    fail(e)
  } finally {
    busy.value = null
  }
}

async function finish(outcome: 'solved' | 'gave_up', confidence?: number) {
  if (!session.value || busy.value) return
  busy.value = 'finish'
  error.value = null
  askConfidence.value = false
  confirmGiveUp.value = false
  try {
    await timer.flush()
    const r = await api.lldFinish(session.value.id, outcome, confidence)
    finishResult.value = r.finish
    session.value = r.session
    tab.value = 'interview'
    scrollDown()
  } catch (e) {
    fail(e)
  } finally {
    busy.value = null
  }
}

let giveUpTimer: ReturnType<typeof setTimeout> | undefined
function giveUp() {
  if (!confirmGiveUp.value) {
    confirmGiveUp.value = true
    clearTimeout(giveUpTimer)
    giveUpTimer = setTimeout(() => (confirmGiveUp.value = false), 3000)
    return
  }
  finish('gave_up')
}

function openHelp() {
  helpRevealed.value = true
  tab.value = 'help'
}
function openWalkthrough() {
  walkRevealed.value = true
  tab.value = 'walk'
}

const minutes = computed(() => Math.floor((session.value?.active_seconds ?? 0) / 60))
const hasAnswered = computed(() => !!session.value?.messages.some((m) => m.role === 'user'))

const CONFIDENCE = [
  { v: 0, label: 'Confident', hint: 'I could design it again from scratch' },
  { v: 1, label: 'Unsure', hint: 'Got there, but shaky on parts' },
  { v: 2, label: 'Not confident', hint: 'Mostly guided by the interviewer' },
]
</script>

<template>
  <div v-if="loadError" class="bento-page">
    <div class="bento-grid">
      <GlassCard tone="tint" style="grid-column: span 2; padding: 24px; display: flex; flex-direction: column; gap: 12px">
        <p class="m mu" style="margin: 0">COULD NOT OPEN THIS INTERVIEW</p>
        <div class="error-box">{{ loadError }}</div>
        <RouterLink to="/lld" class="btn-primary btn-sm" style="align-self: flex-start">Back to LLD questions</RouterLink>
      </GlassCard>
    </div>
  </div>

  <div v-else-if="session" class="bento-page lld">
    <div class="bento-glow glow" aria-hidden="true"></div>
    <div class="lgrid">
      <GlassCard tone="dark" as="div" class="lhead">
        <RouterLink to="/lld" class="back" aria-label="Back to LLD questions">←</RouterLink>
        <span class="m mu">LLD</span>
        <h1 class="d ltitle">{{ session.question.title }}</h1>
        <span class="m dtag">{{ session.question.difficulty.toUpperCase() }}</span>
        <template v-if="inProgress">
          <span class="m mu timer" title="Active time (counted only while this tab is visible)">
            ⏱ {{ minutes }} / {{ session.question.target_minutes }} MIN
          </span>
          <span v-if="session.max_help_level" class="m mu">HELP {{ session.max_help_level }}/5</span>
          <button type="button" class="btn-secondary btn-sm" :aria-pressed="tab === 'help'" @click="openHelp">Need Help</button>
          <button type="button" class="btn-secondary btn-sm" :class="{ warn: confirmGiveUp }" :disabled="!!busy" @click="giveUp">
            {{ confirmGiveUp ? 'Click again to give up' : 'Give up' }}
          </button>
          <button type="button" class="btn-primary btn-sm" :disabled="!!busy || !hasAnswered" :title="hasAnswered ? '' : 'Answer at least one stage first'" @click="askConfidence = true">
            Finish interview
          </button>
        </template>
        <span v-else class="m mu timer">INTERVIEW FINISHED</span>
      </GlassCard>

      <GlassCard tone="dark" class="qcard">
        <p class="m mu" style="margin: 0">TARGET {{ session.question.target_minutes }} MIN</p>
        <MarkdownView :source="session.question.prompt_md" class="prompt" />
        <div>
          <h2 class="d" style="margin: 0 0 10px; font-size: 32px">STAGES</h2>
          <StageStepper
            :stages="session.question.stages"
            :current-index="session.stage_index"
            :can-advance="inProgress"
            :busy="!!busy"
            @advance="advance"
          />
        </div>
        <div v-if="session.new_requirement_md" class="twist">
          <p class="m" style="margin: 0 0 6px; color: #c8784e">NEW REQUIREMENT</p>
          <MarkdownView :source="session.new_requirement_md" />
        </div>
      </GlassCard>

      <GlassCard tone="tint" class="icard">
        <div v-if="askConfidence" class="confidence">
          <p class="m mu" style="margin: 0; text-transform: uppercase">How confident are you in this design?</p>
          <div class="row">
            <button v-for="c in CONFIDENCE" :key="c.v" type="button" class="btn-secondary btn-sm" :title="c.hint" :disabled="!!busy" @click="finish('solved', c.v)">{{ c.label }}</button>
            <button type="button" class="m link" @click="askConfidence = false">CANCEL</button>
          </div>
        </div>
        <p v-if="busy === 'finish'" class="m mu" style="margin: 0">THE INTERVIEWER IS GRADING YOUR INTERVIEW AGAINST THE RUBRIC…</p>

        <div class="tabs" role="tablist">
          <button role="tab" type="button" class="m tab" :aria-selected="tab === 'interview'" :class="{ active: tab === 'interview' }" @click="tab = 'interview'">
            Interview
          </button>
          <button v-if="helpRevealed" role="tab" type="button" class="m tab" :aria-selected="tab === 'help'" :class="{ active: tab === 'help' }" @click="tab = 'help'">
            Need Help
          </button>
          <button v-if="walkRevealed" role="tab" type="button" class="m tab" :aria-selected="tab === 'walk'" :class="{ active: tab === 'walk' }" @click="tab = 'walk'">
            Walkthrough
          </button>
        </div>

        <div v-show="tab === 'interview'" class="interview">
          <div ref="scroller" class="thread">
            <LldResult
              v-if="!inProgress"
              :session="session"
              :finish="finishResult"
              class="result-block"
              @restart="open"
              @walkthrough="openWalkthrough"
            />
            <LldTranscript :messages="session.messages" :pending="pending" :busy="busy === 'send'" />
          </div>
          <div v-if="error" class="error-box small">{{ error }} <RouterLink to="/settings" class="ai-settings">AI settings →</RouterLink></div>
          <LldComposer v-if="inProgress" :session-id="session.id" :busy="busy === 'send'" :send="send" />
        </div>
        <HelpPanel
          v-if="helpRevealed"
          v-show="tab === 'help'"
          lld
          embedded
          class="side"
          :session-id="session.id"
          code=""
          :finished="!inProgress"
          @level-changed="(l) => session && (session.max_help_level = Math.max(session.max_help_level, l))"
        />
        <WalkthroughPanel v-if="walkRevealed" v-show="tab === 'walk'" lld class="side" :session-id="session.id" />
      </GlassCard>
    </div>
  </div>

  <div v-else class="bento-page"><p class="m mu" style="padding: 24px">LOADING INTERVIEW…</p></div>
</template>

<style scoped>
.lld {
  height: 100%;
  min-height: 0;
}
.glow {
  background: radial-gradient(640px 520px at 20% 30%, rgba(109, 0, 26, 0.9), transparent 70%),
    radial-gradient(560px 460px at 85% 60%, rgba(109, 0, 26, 0.6), transparent 70%),
    radial-gradient(520px 320px at 60% 100%, rgba(241, 230, 207, 0.1), transparent 70%);
}
.lgrid {
  position: relative;
  height: 100%;
  box-sizing: border-box;
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 2fr);
  grid-template-rows: auto minmax(0, 1fr);
  gap: 18px;
  padding: 24px;
}
.lhead {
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
.back:focus-visible,
.link:focus-visible,
.tab:focus-visible {
  outline: 2px solid #c8784e;
  outline-offset: 2px;
}
.ltitle {
  margin: 0;
  font-size: 30px;
  text-transform: uppercase;
}
.dtag {
  padding: 6px 12px;
  border-radius: 999px;
  background: rgba(200, 120, 78, 0.15);
  color: #c8784e;
}
.timer {
  margin-left: auto;
}
.warn {
  color: #c8784e;
}
.qcard {
  padding: 24px;
  overflow: auto;
  display: flex;
  flex-direction: column;
  gap: 18px;
}
.prompt {
  font-size: 14px;
  line-height: 1.65;
}
.twist {
  border-radius: 20px;
  padding: 14px 16px;
  background: rgba(200, 120, 78, 0.14);
  border: 1px solid rgba(200, 120, 78, 0.4);
  font-size: 14px;
  line-height: 1.6;
}
.icard {
  padding: 22px;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.confidence {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 16px;
  border-radius: 20px;
  background: rgba(0, 0, 0, 0.25);
}
.confidence .row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}
.link {
  min-height: 44px;
  border: 0;
  background: none;
  color: #f1e6cf;
  cursor: pointer;
}
.tabs {
  display: flex;
  gap: 4px;
  padding: 4px;
  border-radius: 999px;
  background: rgba(0, 0, 0, 0.25);
  align-self: flex-start;
}
.tab {
  min-height: 36px;
  padding: 0 16px;
  border: 0;
  border-radius: 999px;
  background: transparent;
  color: rgba(241, 230, 207, 0.7);
  cursor: pointer;
  text-transform: uppercase;
  position: relative;
}
.tab::after {
  content: '';
  position: absolute;
  inset: -4px 0;
}
.tab.active {
  background: #f1e6cf;
  color: #0a0a0b;
}
.interview,
.side {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.side {
  overflow: auto;
}
.thread {
  flex: 1;
  min-height: 0;
  overflow: auto;
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding-right: 4px;
}
.result-block {
  border-radius: 20px;
  padding: 14px 16px;
  background: rgba(0, 0, 0, 0.25);
}
.small {
  font-size: 12px;
}
@media (max-width: 1100px) {
  .lld {
    height: auto;
    min-height: 100%;
  }
  .lgrid {
    height: auto;
    grid-template-columns: minmax(0, 1fr);
    grid-template-rows: auto;
  }
  .icard {
    height: 80vh;
  }
}
</style>
