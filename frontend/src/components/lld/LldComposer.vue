<script setup lang="ts">
import { CodeEditor as VueMonacoEditor } from '@/components/bento/codeEditor'
import { computed, ref, watch } from 'vue'
import { DIAGRAM_TEMPLATE } from '@/lib/mermaidBlocks'
import { BENTO_EDITOR_OPTIONS, BENTO_THEME, defineBentoTheme } from '@/components/bento/monacoTheme'
import MermaidView from '../MermaidView.vue'

/** Answer box for the interview: text, plus an optional code sketch and a
 * Mermaid class diagram. Code and diagram evolve over the interview, so they
 * are attached to a message only when they changed since you last sent them.
 * Drafts are kept in localStorage per session, so a refresh loses nothing. */
const props = defineProps<{
  sessionId: number
  busy: boolean
  send: (body: { text: string; code?: string; diagram?: string }) => Promise<boolean>
}>()

type Tab = 'text' | 'code' | 'diagram'
const tab = ref<Tab>('text')
const text = ref('')
const code = ref('')
const diagram = ref(DIAGRAM_TEMPLATE)
const sentCode = ref('')
const sentDiagram = ref(DIAGRAM_TEMPLATE)

const key = () => `lld-draft-${props.sessionId}`
function load() {
  try {
    const d = JSON.parse(localStorage.getItem(key()) ?? 'null')
    text.value = d?.text ?? ''
    code.value = d?.code ?? ''
    diagram.value = d?.diagram ?? DIAGRAM_TEMPLATE
    sentCode.value = d?.sentCode ?? ''
    sentDiagram.value = d?.sentDiagram ?? DIAGRAM_TEMPLATE
  } catch {
    /* corrupted draft: start clean */
  }
}
watch(() => props.sessionId, load, { immediate: true })
watch([text, code, diagram, sentCode, sentDiagram], () => {
  localStorage.setItem(
    key(),
    JSON.stringify({ text: text.value, code: code.value, diagram: diagram.value, sentCode: sentCode.value, sentDiagram: sentDiagram.value }),
  )
})

const codeChanged = computed(() => !!code.value.trim() && code.value !== sentCode.value)
const diagramChanged = computed(() => !!diagram.value.trim() && diagram.value !== sentDiagram.value)
const canSend = computed(() => !props.busy && (!!text.value.trim() || codeChanged.value || diagramChanged.value))

async function submit() {
  if (!canSend.value) return
  const body: { text: string; code?: string; diagram?: string } = { text: text.value.trim() }
  if (codeChanged.value) body.code = code.value
  if (diagramChanged.value) body.diagram = diagram.value
  if (await props.send(body)) {
    text.value = ''
    if (body.code) sentCode.value = body.code
    if (body.diagram) sentDiagram.value = body.diagram
    tab.value = 'text'
  }
}

function onKey(e: KeyboardEvent) {
  if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
    e.preventDefault()
    submit()
  }
}

const editorOptions = { ...BENTO_EDITOR_OPTIONS, fontSize: 13, lineHeight: 22, padding: { top: 12 }, automaticLayout: true }
</script>

<template>
  <div class="composer" @keydown="onKey">
    <div class="tabs" role="tablist">
      <button type="button" role="tab" class="m" :aria-selected="tab === 'text'" :class="{ active: tab === 'text' }" @click="tab = 'text'">Answer</button>
      <button type="button" role="tab" class="m" :aria-selected="tab === 'code'" :class="{ active: tab === 'code' }" @click="tab = 'code'">
        Code <span v-if="codeChanged" class="dot" title="Changed: will be attached">●</span>
      </button>
      <button type="button" role="tab" class="m" :aria-selected="tab === 'diagram'" :class="{ active: tab === 'diagram' }" @click="tab = 'diagram'">
        Class diagram <span v-if="diagramChanged" class="dot" title="Changed: will be attached">●</span>
      </button>
      <span class="spacer" />
      <span class="m mu">CTRL+ENTER TO SEND</span>
    </div>

    <textarea
      v-show="tab === 'text'"
      v-model="text"
      class="text"
      rows="4"
      maxlength="8000"
      placeholder="Talk through your thinking, as you would to an interviewer."
    />
    <div v-if="tab === 'code'" class="code">
      <VueMonacoEditor v-model:value="code" language="python" :theme="BENTO_THEME" :options="editorOptions" @before-mount="defineBentoTheme" />
    </div>
    <div v-if="tab === 'diagram'" class="diagram">
      <textarea v-model="diagram" class="mmd" spellcheck="false" aria-label="Mermaid class diagram source" />
      <MermaidView :source="diagram" class="preview" />
    </div>

    <div class="foot">
      <span class="muted small">
        <template v-if="codeChanged || diagramChanged">
          Will attach: {{ [codeChanged && 'code', diagramChanged && 'diagram'].filter(Boolean).join(' + ') }}
        </template>
      </span>
      <span class="spacer" />
      <button type="button" class="btn-primary btn-sm" :disabled="!canSend" @click="submit">{{ busy ? 'Sending…' : 'Send' }}</button>
    </div>
  </div>
</template>

<style scoped>
.composer {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.tabs {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px;
}
.tabs button {
  min-height: 36px;
  border: none;
  background: none;
  color: rgba(241, 230, 207, 0.7);
  border-radius: 999px;
  padding: 0 14px;
  cursor: pointer;
  text-transform: uppercase;
  position: relative;
}
.tabs button::after {
  content: '';
  position: absolute;
  inset: -4px 0;
}
.tabs button.active {
  color: #0a0a0b;
  background: #f1e6cf;
}
.tabs button:focus-visible {
  outline: 2px solid #c8784e;
  outline-offset: 2px;
}
.dot {
  color: #c8784e;
  font-size: 10px;
}
.tabs button.active .dot {
  color: #6d001a;
}
.spacer {
  flex: 1;
}
.text,
.mmd {
  width: 100%;
  box-sizing: border-box;
  border-radius: 20px;
  border: 1px solid rgba(241, 230, 207, 0.16);
  background: rgba(0, 0, 0, 0.3);
  color: #f1e6cf;
  padding: 12px 16px;
  font: 14px/1.6 Inter, system-ui, sans-serif;
}
.text {
  resize: vertical;
}
.text::placeholder {
  color: rgba(241, 230, 207, 0.6);
}
.text:focus-visible,
.mmd:focus-visible {
  outline: 2px solid #c8784e;
  outline-offset: 2px;
}
.code {
  height: 220px;
  border-radius: 20px;
  overflow: hidden;
  background: rgba(0, 0, 0, 0.3);
}
.diagram {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  height: 240px;
}
.mmd {
  font: 12px 'JetBrains Mono', monospace;
  resize: none;
  height: 100%;
}
.preview {
  border-radius: 20px;
  padding: 8px;
  background: rgba(0, 0, 0, 0.3); /* Mermaid renders with its dark theme */
  overflow: auto;
}
.foot {
  display: flex;
  align-items: center;
  gap: 8px;
}
</style>
