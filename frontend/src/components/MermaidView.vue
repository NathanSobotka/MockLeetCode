<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'

/** Renders Mermaid source (e.g. a classDiagram) to SVG.
 * - Mermaid is imported lazily: it is large, and only LLD pages need it.
 * - securityLevel 'strict' makes Mermaid sanitise labels and drop click handlers/scripts,
 *   so the SVG it returns is safe to insert.
 * - Rendering is debounced so typing in the editor doesn't re-render on every key.
 * - A syntax error keeps the last good diagram and shows the message under it. */
const props = withDefaults(defineProps<{ source: string; debounceMs?: number }>(), { debounceMs: 300 })

const svg = ref('')
const error = ref<string | null>(null)
let seq = 0
let timer: ReturnType<typeof setTimeout> | undefined
let mermaidP: Promise<typeof import('mermaid').default> | null = null

function loadMermaid() {
  if (!mermaidP) {
    mermaidP = import('mermaid').then((mod) => {
      const m = mod.default
      m.initialize({ startOnLoad: false, securityLevel: 'strict', theme: 'dark', fontFamily: 'inherit' })
      return m
    })
  }
  return mermaidP
}

async function render(src: string) {
  const mine = ++seq
  const text = src.trim()
  if (!text) {
    svg.value = ''
    error.value = null
    return
  }
  try {
    const m = await loadMermaid()
    const { svg: out } = await m.render(`mmd-${mine}-${Math.random().toString(36).slice(2, 8)}`, text)
    if (mine === seq) {
      svg.value = out
      error.value = null
    }
  } catch (e) {
    if (mine === seq) error.value = (e as Error).message?.split('\n').slice(0, 3).join('\n') || 'Invalid diagram'
  }
}

watch(
  () => props.source,
  (src) => {
    clearTimeout(timer)
    timer = setTimeout(() => render(src), props.debounceMs)
  },
  { immediate: true },
)
onBeforeUnmount(() => clearTimeout(timer))
</script>

<template>
  <div class="mermaid-view">
    <!-- eslint-disable-next-line vue/no-v-html -- sanitised by Mermaid (securityLevel: strict) -->
    <div v-if="svg" class="svg" v-html="svg" />
    <p v-else-if="!error" class="muted small">The diagram preview appears here.</p>
    <pre v-if="error" class="err">{{ error }}</pre>
  </div>
</template>

<style scoped>
.mermaid-view {
  overflow: auto;
}
.svg :deep(svg) {
  max-width: 100%;
  height: auto;
}
.err {
  color: var(--fail);
  font-size: 12px;
  white-space: pre-wrap;
  margin: 6px 0 0;
}
.small {
  font-size: 12px;
}
</style>
