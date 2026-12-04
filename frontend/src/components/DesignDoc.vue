<script setup lang="ts">
import { computed } from 'vue'
import { splitMermaid } from '@/lib/mermaidBlocks'
import MarkdownView from './MarkdownView.vue'
import MermaidView from './MermaidView.vue'

/** Markdown with ```mermaid blocks drawn as diagrams (used for reference designs). */
const props = defineProps<{ source: string }>()
const parts = computed(() => splitMermaid(props.source ?? ''))
</script>

<template>
  <div class="design-doc">
    <template v-for="(p, i) in parts" :key="i">
      <MermaidView v-if="p.kind === 'mermaid'" :source="p.text" :debounce-ms="0" class="diagram" />
      <MarkdownView v-else :source="p.text" />
    </template>
  </div>
</template>

<style scoped>
.diagram {
  background: var(--panel-2);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 8px;
  margin: 8px 0;
}
</style>
