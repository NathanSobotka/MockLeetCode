<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import { ApiError, api } from '@/api/client'
import type { ChatState } from '@/api/types'
import MarkdownView from './MarkdownView.vue'

/** Free-form tutor chat. It sees the current code but never the hints or the
 * solution while the attempt is in progress, and never affects scoring. */
const props = defineProps<{ sessionId: number | null; code: string }>()
const emit = defineEmits<{ openHelp: [] }>()

const state = ref<ChatState | null>(null)
const draft = ref('')
const pending = ref<string | null>(null) // shown immediately while the reply loads
const busy = ref(false)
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
      state.value = await api.chat(id)
      scrollDown()
    } catch (e) {
      error.value = (e as Error).message
    }
  },
  { immediate: true },
)

async function send() {
  const text = draft.value.trim()
  if (!text || props.sessionId === null || busy.value) return
  busy.value = true
  error.value = null
  pending.value = text
  draft.value = ''
  scrollDown()
  try {
    state.value = await api.sendChat(props.sessionId, text, props.code)
  } catch (e) {
    draft.value = text // give the message back so it isn't lost
    error.value = e instanceof ApiError ? e.message : 'Could not reach the server.'
  } finally {
    pending.value = null
    busy.value = false
    scrollDown()
  }
}

/** Send a prepared question (suggestion pills, "Ask Claude why" on the result screen). */
async function ask(text: string) {
  draft.value = text
  await send()
}
defineExpose({ ask })

function onKey(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    send()
  }
}
</script>

<template>
  <div class="chat">
    <p v-if="state?.open_mode" class="mu note">
      This attempt is finished, so the tutor can now discuss solutions freely.
    </p>

    <div ref="scroller" class="thread" aria-live="polite">
      <div v-for="msg in state?.messages ?? []" :key="msg.id" class="msg" :class="msg.role">
        <MarkdownView v-if="msg.role === 'assistant'" :source="msg.content" />
        <div v-else class="plain">{{ msg.content }}</div>
      </div>
      <div v-if="pending" class="msg user"><div class="plain">{{ pending }}</div></div>
      <div v-if="busy" class="m mu">CLAUDE IS TYPING…</div>
    </div>

    <div v-if="error" class="error-box small">{{ error }} <RouterLink to="/settings" class="ai-settings">AI settings →</RouterLink></div>

    <div class="compose">
      <textarea
        v-model="draft"
        rows="1"
        maxlength="2000"
        placeholder="Ask about your code…"
        aria-label="Message the tutor (Enter to send, Shift+Enter for a new line)"
        :disabled="sessionId === null"
        @keydown="onKey"
      />
      <button class="send" aria-label="Send" :disabled="busy || !draft.trim() || sessionId === null" @click="send">↑</button>
    </div>
  </div>
</template>

<style scoped>
/* Bento "Ask Claude" chat: thread grows, the pill input stays pinned to the bottom. */
.chat {
  display: flex;
  flex-direction: column;
  gap: 10px;
  flex: 1;
  min-height: 0;
}
.note {
  margin: 0;
  font-size: 13px;
  line-height: 1.6;
}
.small {
  font-size: 12px;
}
.thread {
  flex: 1;
  min-height: 0;
  overflow: auto;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.thread:empty {
  display: none;
}
.msg {
  border-radius: 18px;
  padding: 8px 14px;
  font-size: 13px;
  line-height: 1.6;
}
.msg.assistant {
  background: rgba(0, 0, 0, 0.25);
}
.msg.user {
  align-self: flex-end;
  max-width: 85%;
  background: rgba(241, 230, 207, 0.12);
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
.compose {
  margin-top: auto;
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 46px;
  padding: 0 2px 0 18px;
  border-radius: 999px;
  background: rgba(0, 0, 0, 0.3);
  flex-shrink: 0;
}
.compose textarea {
  flex: 1;
  resize: none;
  border: 0;
  background: transparent;
  color: #f1e6cf;
  font: 13px Inter, system-ui, sans-serif;
  padding: 12px 0;
  line-height: 20px;
  height: 44px;
  outline: none;
}
.compose textarea::placeholder {
  color: rgba(241, 230, 207, 0.7);
}
.compose:focus-within {
  outline: 2px solid #c8784e;
  outline-offset: 2px;
}
/* 44px hit area (accessibility minimum) drawn as the mockup's 36px cream circle;
   with 2px right padding its centre lands where the mockup's does (24px in). */
.send {
  width: 44px;
  height: 44px;
  flex-shrink: 0;
  padding: 0;
  border: 0;
  border-radius: 999px;
  background: radial-gradient(circle, #f1e6cf 17.5px, transparent 18px);
  color: #0a0a0b;
  font-weight: 700;
  font-size: 15px;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}
.send:disabled {
  opacity: 1;
  cursor: default;
}
</style>
