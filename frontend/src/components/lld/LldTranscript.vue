<script setup lang="ts">
import { computed } from 'vue'
import type { LldMessage } from '@/api/types'
import { STAGE_TITLES } from '@/lib/mermaidBlocks'
import MarkdownView from '../MarkdownView.vue'
import MermaidView from '../MermaidView.vue'

/** The interview conversation, with a divider where each stage starts. */
const props = defineProps<{ messages: LldMessage[]; pending?: string | null; busy?: boolean }>()

const firstOfStage = computed(() => {
  const seen = new Set<string>()
  const ids = new Set<number>()
  for (const m of props.messages) {
    if (!seen.has(m.stage)) {
      seen.add(m.stage)
      ids.add(m.id)
    }
  }
  return ids
})
</script>

<template>
  <div class="transcript">
    <p v-if="!messages.length && !pending" class="mu small">
      The interviewer is waiting. A good first move: ask clarifying questions and state your assumptions.
    </p>
    <template v-for="m in messages" :key="m.id">
      <div v-if="firstOfStage.has(m.id)" class="divider m">{{ STAGE_TITLES[m.stage] ?? m.stage }}</div>
      <div class="msg" :class="m.role">
        <div class="who m">{{ m.role === 'user' ? 'You' : 'Interviewer' }}</div>
        <MarkdownView v-if="m.role === 'interviewer'" :source="m.text" />
        <div v-else-if="m.text" class="plain">{{ m.text }}</div>
        <MermaidView v-if="m.diagram" :source="m.diagram" :debounce-ms="0" class="att" />
        <details v-if="m.code" class="att">
          <summary class="small">Attached code ({{ m.code.split('\n').length }} lines)</summary>
          <pre><code>{{ m.code }}</code></pre>
        </details>
      </div>
    </template>
    <div v-if="pending" class="msg user"><div class="plain">{{ pending }}</div></div>
    <div v-if="busy" class="m mu">INTERVIEWER IS THINKING…</div>
  </div>
</template>

<style scoped>
.transcript {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.small {
  font-size: 13px;
  margin: 0;
}
.divider {
  color: rgba(241, 230, 207, 0.7);
  text-transform: uppercase;
  border-top: 1px solid rgba(241, 230, 207, 0.12);
  padding-top: 10px;
}
.msg {
  border-radius: 20px;
  padding: 10px 16px;
  max-width: 88%;
  font-size: 14px;
  line-height: 1.6;
}
.msg.interviewer {
  background: rgba(0, 0, 0, 0.28);
}
.msg.user {
  align-self: flex-end;
  background: rgba(241, 230, 207, 0.14);
}
.who {
  margin-bottom: 4px;
  color: rgba(241, 230, 207, 0.7);
  text-transform: uppercase;
}
.plain {
  white-space: pre-wrap;
  word-break: break-word;
}
.att {
  margin-top: 8px;
  background: rgba(0, 0, 0, 0.3);
  border-radius: 14px;
  padding: 8px 10px;
}
.att pre {
  margin: 6px 0 0;
  overflow: auto;
  font: 12px 'JetBrains Mono', monospace;
}
.msg :deep(p:first-child) {
  margin-top: 0;
}
.msg :deep(p:last-child) {
  margin-bottom: 0;
}
</style>
