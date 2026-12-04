<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { ApiError, api } from '@/api/client'
import type { HelpState } from '@/api/types'
import MarkdownView from './MarkdownView.vue'

/** Need Help: hidden until opened; each level must be asked for explicitly.
 * lld=true uses the LLD interview endpoints and design-oriented wording. */
const props = defineProps<{ sessionId: number | null; code: string; finished: boolean; embedded?: boolean; lld?: boolean }>()
const emit = defineEmits<{ close: []; levelChanged: [level: number] }>()

const state = ref<HelpState | null>(null)
const busy = ref(false)
const error = ref<string | null>(null)
const confirming = ref(false)
const question = ref('')
const scroller = ref<HTMLElement | null>(null)

const CODE_LEVELS: Record<number, string> = {
  1: 'Guiding questions',
  2: 'A nudge toward the idea',
  3: 'Steps with a worked example',
  4: 'Pseudocode',
  5: 'The full solution',
}
const LLD_LEVELS: Record<number, string> = {
  1: 'Guiding questions',
  2: 'A nudge toward a gap',
  3: 'Main classes as steps',
  4: 'A class skeleton',
  5: 'The reference design',
}
const LEVEL_INFO = computed(() => (props.lld ? LLD_LEVELS : CODE_LEVELS))
const thing = computed(() => (props.lld ? 'question' : 'problem'))
const answerWord = computed(() => (props.lld ? 'reference design' : 'solution'))

async function scrollDown() {
  await nextTick()
  scroller.value?.scrollTo({ top: scroller.value.scrollHeight })
}

watch(
  () => props.sessionId,
  async (id) => {
    state.value = null
    confirming.value = false
    if (id === null) return
    try {
      state.value = props.lld ? await api.lldHelp(id) : await api.help(id)
      scrollDown()
    } catch (e) {
      error.value = (e as Error).message
    }
  },
  { immediate: true },
)

async function act(fn: () => Promise<HelpState>) {
  busy.value = true
  error.value = null
  try {
    state.value = await fn()
    emit('levelChanged', state.value.level)
    scrollDown()
    return true
  } catch (e) {
    if (e instanceof ApiError && e.code === 'confirm_required') {
      confirming.value = true
    } else {
      error.value = e instanceof ApiError ? e.message : 'Could not reach the server.'
    }
    return false
  } finally {
    busy.value = false
  }
}

function next(confirm = false) {
  if (props.sessionId === null) return
  const id = props.sessionId
  confirming.value = false
  act(() => (props.lld ? api.lldHelpNext(id, confirm) : api.helpNext(id, props.code, confirm)))
}

async function ask() {
  if (props.sessionId === null || !question.value.trim()) return
  const id = props.sessionId
  const q = question.value
  if (await act(() => (props.lld ? api.lldHelpAsk(id, q) : api.helpAsk(id, q, props.code)))) question.value = ''
}

function onKey(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    ask()
  }
}

const level = () => state.value?.level ?? 0
</script>

<template>
  <aside class="help">
    <header class="head">
      <b v-if="!embedded">Need Help</b>
      <span class="levels" :aria-label="`Help level ${level()} of 5`">
        <span v-for="n in 5" :key="n" class="pip" :class="{ on: n <= level() }" :title="`${n}: ${LEVEL_INFO[n]}`">{{ n }}</span>
      </span>
      <span class="spacer" />
      <button v-if="!embedded" class="small-btn" title="Hide the help panel (your help is kept)" @click="emit('close')">Close</button>
    </header>

    <p class="muted small note">
      Each level reveals a bit more and adds to this attempt's struggle score, so the {{ thing }} comes back for review sooner.
      <template v-if="lld">The coach sees the recent interview conversation.</template>
      <template v-else>The coach sees your current code and your latest failing test.</template>
    </p>

    <div ref="scroller" class="thread">
      <p v-if="state && !state.messages.length" class="muted">
        Start with level 1: a few questions to get you thinking, without giving anything away.
      </p>
      <div v-for="msg in state?.messages ?? []" :key="msg.id" class="msg" :class="msg.role">
        <div class="meta muted small">{{ msg.role === 'user' ? 'You' : `Coach · level ${msg.level}` }}</div>
        <MarkdownView :source="msg.content" />
      </div>
      <div v-if="busy" class="muted small">Coach is thinking…</div>
    </div>

    <div v-if="error" class="error-box small">{{ error }} <RouterLink to="/settings" class="ai-settings">AI settings →</RouterLink></div>

    <div v-if="finished" class="muted small">This attempt is finished. Start a new attempt to ask for help again.</div>
    <template v-else>
      <div v-if="confirming" class="confirm">
        <b>Show the {{ answerWord }}?</b>
        <span class="small">This sets this attempt's struggle score high, and the {{ thing }} comes back for review soon.</span>
        <div class="row">
          <button class="danger" :disabled="busy" @click="next(true)">Yes, show the {{ answerWord }}</button>
          <button :disabled="busy" @click="confirming = false">Keep trying</button>
        </div>
      </div>
      <div v-else-if="level() < 5" class="row">
        <button class="next" :disabled="busy || sessionId === null" @click="next()">
          {{ level() === 0 ? 'Get level 1 help' : 'Next level' }}: {{ LEVEL_INFO[level() + 1] }}
        </button>
      </div>

      <div v-if="level() > 0" class="ask">
        <textarea
          v-model="question"
          rows="2"
          maxlength="2000"
          placeholder="Ask a follow-up at this level (Enter to send, Shift+Enter for a new line)"
          :disabled="busy"
          @keydown="onKey"
        />
        <button :disabled="busy || !question.trim()" @click="ask">Send</button>
      </div>
    </template>
  </aside>
</template>

<style scoped>
.help {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: var(--panel);
  padding: 8px 12px;
  min-height: 0;
  gap: 8px;
}
.head,
.row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.spacer {
  flex: 1;
}
.small {
  font-size: 12px;
}
.small-btn {
  padding: 2px 10px;
  font-size: 12px;
}
.note {
  margin: 0;
}
.levels {
  display: flex;
  gap: 3px;
}
.pip {
  width: 18px;
  height: 18px;
  border-radius: 50%;
  border: 1px solid var(--border);
  font-size: 11px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--muted);
}
.pip.on {
  background: #f1e6cf;
  border-color: #f1e6cf;
  color: #0a0a0b;
  color: var(--text);
}
.thread {
  flex: 1;
  min-height: 0;
  overflow: auto;
  display: flex;
  flex-direction: column;
  gap: 10px;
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
.msg :deep(p:first-child) {
  margin-top: 0;
}
.msg :deep(p:last-child) {
  margin-bottom: 0;
}
.next {
  background: rgba(200, 120, 78, 0.2);
  border-color: #c8784e;
  color: #f1e6cf;
  border-radius: 999px;
  min-height: 44px;
  padding: 0 18px;
  font-weight: 600;
}
.confirm {
  border: 1px solid var(--fail);
  border-radius: 6px;
  padding: 8px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.danger {
  border-color: var(--fail);
  color: var(--fail);
}
.ask {
  display: flex;
  gap: 6px;
  align-items: flex-end;
}
.ask textarea {
  flex: 1;
  resize: vertical;
}
</style>
