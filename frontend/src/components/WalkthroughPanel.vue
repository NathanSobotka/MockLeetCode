<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { ApiError, api } from '@/api/client'
import type { WalkthroughState } from '@/api/types'
import MarkdownView from './MarkdownView.vue'

/** Structured, step-by-step lesson, offered after Give Up. The coach teaches
 * one step at a time and asks you to do each step; it never changes scores.
 * Used by both the coding workspace (lld=false) and the LLD workspace. */
const props = withDefaults(defineProps<{ sessionId: number | null; code?: string; lld?: boolean }>(), {
  code: '',
  lld: false,
})

const state = ref<WalkthroughState | null>(null)
const draft = ref('')
const pending = ref<string | null>(null)
const busy = ref<null | 'start' | 'reply' | 'stuck' | 'next'>(null)
const error = ref<string | null>(null)
const scroller = ref<HTMLElement | null>(null)

async function scrollDown() {
  await nextTick()
  scroller.value?.scrollTo({ top: scroller.value.scrollHeight })
}

watch(
  () => props.sessionId,
  async (id) => {
    state.value = null
    error.value = null
    if (id === null) return
    try {
      state.value = await api.walkthrough(id, props.lld)
      scrollDown()
    } catch (e) {
      error.value = (e as Error).message
    }
  },
  { immediate: true },
)

async function act(action: 'start' | 'reply' | 'stuck' | 'next') {
  if (props.sessionId === null || busy.value) return
  const message = action === 'reply' ? draft.value.trim() : undefined
  if (action === 'reply' && !message) return
  busy.value = action
  error.value = null
  if (message) {
    pending.value = message
    draft.value = ''
  }
  scrollDown()
  try {
    state.value = await api.walkAction(props.sessionId, action, { message, code: props.code || undefined }, props.lld)
  } catch (e) {
    if (message) draft.value = message // give it back so nothing is lost
    error.value = e instanceof ApiError ? e.message : 'Could not reach the server.'
  } finally {
    pending.value = null
    busy.value = null
    scrollDown()
  }
}

function onKey(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    act('reply')
  }
}

const current = computed(() => state.value?.steps[(state.value?.step ?? 1) - 1])
const isLast = computed(() => !!state.value && state.value.step === state.value.total)
/** Index of the first message of each step, to draw a divider there. */
const firstOfStep = computed(() => {
  const seen = new Set<number>()
  const out = new Set<number>()
  for (const m of state.value?.messages ?? []) {
    if (!seen.has(m.step)) {
      seen.add(m.step)
      out.add(m.id)
    }
  }
  return out
})
const busyLabel = computed(() =>
  busy.value === 'start' || busy.value === 'next' ? 'Coach is preparing the step…' : busy.value ? 'Coach is thinking…' : '',
)
</script>

<template>
  <div class="walk">
    <!-- Not available (still attempting) -->
    <p v-if="state && !state.available" class="muted small">
      The step-by-step walkthrough opens after you give up on this attempt.
    </p>

    <!-- Intro -->
    <div v-else-if="state && !state.started" class="intro">
      <h3>Learn it step by step</h3>
      <p class="small">
        A coach takes you through how to approach this {{ lld ? 'design' : 'problem' }}, one step at a time.
        Each step is explained briefly, then <b>you</b> do it and the coach checks your answer.
      </p>
      <ol class="small plan">
        <li v-for="s in state.steps" :key="s.key">{{ s.title }}</li>
      </ol>
      <p class="muted small">
        Your score for this attempt is already recorded, and the walkthrough doesn't change it. The
        {{ lld ? 'question' : 'problem' }} comes back for review, and only solving it fully on your own counts
        towards mastery.
      </p>
      <button class="primary" :disabled="!!busy" @click="act('start')">
        {{ busy ? 'Starting…' : 'Start the walkthrough' }}
      </button>
    </div>

    <!-- Running / finished -->
    <template v-else-if="state">
      <ol class="stepper" :aria-label="`Step ${Math.min(state.step, state.total)} of ${state.total}`">
        <li
          v-for="(s, i) in state.steps"
          :key="s.key"
          :class="{ done: i + 1 < state.step, current: i + 1 === state.step }"
          :title="s.title"
        >
          <span class="dot">{{ i + 1 < state.step ? '✓' : i + 1 }}</span>
          <span class="label">{{ s.title }}</span>
        </li>
      </ol>

      <div ref="scroller" class="thread">
        <template v-for="msg in state.messages" :key="msg.id">
          <div v-if="firstOfStep.has(msg.id)" class="divider">
            Step {{ msg.step }} · {{ state.steps[msg.step - 1]?.title }}
          </div>
          <div class="msg" :class="msg.role">
            <MarkdownView v-if="msg.role === 'assistant'" :source="msg.content" />
            <div v-else class="plain">{{ msg.content }}</div>
          </div>
        </template>
        <div v-if="pending" class="msg user"><div class="plain">{{ pending }}</div></div>
        <div v-if="busy" class="muted small">{{ busyLabel }}</div>
        <div v-if="state.finished" class="finished">
          <b>Walkthrough complete.</b> Try it again from scratch with <i>Practise again</i>, or wait for the review.
          Only a solve on your own counts towards mastery.
        </div>
      </div>

      <div v-if="error" class="error-box small">{{ error }} <RouterLink to="/settings" class="ai-settings">AI settings →</RouterLink></div>

      <template v-if="!state.finished">
        <div class="compose">
          <textarea
            v-model="draft"
            rows="3"
            maxlength="4000"
            :placeholder="`Your answer for “${current?.title}” (Enter to send, Shift+Enter for a new line)`"
            @keydown="onKey"
          />
        </div>
        <div class="actions">
          <button :disabled="!!busy || !draft.trim()" @click="act('reply')">Send</button>
          <button :disabled="!!busy" title="Get a more concrete explanation and an easier question" @click="act('stuck')">
            I'm stuck, explain
          </button>
          <span class="spacer" />
          <span v-if="state.step_done" class="ready small">Step complete ✓</span>
          <button
            :class="{ primary: state.step_done }"
            :disabled="!!busy"
            :title="state.step_done ? '' : 'You can move on, but try the step first'"
            @click="act('next')"
          >
            {{ isLast ? 'Finish walkthrough' : 'Next step →' }}
          </button>
        </div>
        <p v-if="!lld" class="muted tiny">Your current editor code is sent with each message so the coach can review it.</p>
      </template>
    </template>

    <div v-else-if="error" class="error-box small">{{ error }} <RouterLink to="/settings" class="ai-settings">AI settings →</RouterLink></div>
  </div>
</template>

<style scoped>
.walk {
  display: flex;
  flex-direction: column;
  height: 100%;
  gap: 8px;
  min-height: 0;
}
.small {
  font-size: 12px;
}
.tiny {
  font-size: 11px;
  margin: 0;
}
.intro h3 {
  margin: 4px 0 6px;
}
.plan {
  margin: 6px 0;
  padding-left: 20px;
}
.stepper {
  list-style: none;
  display: flex;
  gap: 4px;
  margin: 0;
  padding: 0;
  overflow-x: auto;
}
.stepper li {
  display: flex;
  align-items: center;
  gap: 4px;
  color: var(--muted);
  font-size: 11px;
  white-space: nowrap;
  padding: 2px 6px 2px 2px;
  border-radius: 12px;
}
.stepper .dot {
  display: inline-grid;
  place-items: center;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  border: 1px solid var(--border);
  font-size: 10px;
}
.stepper li:not(.current) .label {
  display: none; /* only the current step is named, to save space; titles are in the tooltip */
}
.stepper li.done .dot {
  background: #f1e6cf;
  border-color: #f1e6cf;
  color: #0a0a0b;
}
.stepper li.current {
  color: var(--text);
  background: var(--panel-2);
}
.stepper li.current .dot {
  border-color: #c8784e;
  color: #0a0a0b;
  background: #c8784e;
}
.thread {
  flex: 1;
  min-height: 0;
  overflow: auto;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.divider {
  font-size: 11px;
  color: var(--muted);
  text-transform: uppercase;
  letter-spacing: 0.04em;
  border-top: 1px solid var(--border);
  padding-top: 6px;
}
.msg {
  border-radius: 6px;
  padding: 6px 10px;
}
.msg.assistant {
  background: var(--panel-2);
  border: 1px solid var(--border);
}
.msg.user {
  align-self: flex-end;
  max-width: 85%;
  background: rgba(241, 230, 207, 0.14);
}
.plain {
  white-space: pre-wrap;
  word-break: break-word;
}
.msg :deep(p:first-child) {
  margin-top: 0;
}
.msg :deep(p:last-child) {
  margin-bottom: 0;
}
.finished {
  border: 1px solid rgba(241, 230, 207, 0.3);
  background: rgba(241, 230, 207, 0.08);
  border-radius: 6px;
  padding: 8px 10px;
  font-size: 13px;
}
.compose textarea {
  width: 100%;
  resize: vertical;
  box-sizing: border-box;
}
.actions {
  display: flex;
  gap: 6px;
  align-items: center;
}
.spacer {
  flex: 1;
}
.ready {
  color: #f1e6cf;
}
</style>
