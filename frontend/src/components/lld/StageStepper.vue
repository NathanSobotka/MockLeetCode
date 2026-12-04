<script setup lang="ts">
import { STAGE_TITLES } from '@/lib/mermaidBlocks'

/** Vertical list of the interview stages: done ✓, current (with its goal), upcoming. */
const props = defineProps<{
  stages: { key: string; goal: string }[]
  currentIndex: number // index into stages; >= stages.length when finished
  canAdvance: boolean
  busy?: boolean
}>()
const emit = defineEmits<{ advance: [] }>()

const isLast = () => props.currentIndex === props.stages.length - 1
</script>

<template>
  <ol class="stepper" aria-label="Interview stages">
    <li
      v-for="(s, i) in stages"
      :key="s.key"
      :class="{ done: i < currentIndex, current: i === currentIndex }"
      :aria-current="i === currentIndex ? 'step' : undefined"
    >
      <span class="dot">{{ i < currentIndex ? '✓' : i + 1 }}</span>
      <div class="body">
        <div class="title">{{ STAGE_TITLES[s.key] ?? s.key }}</div>
        <div v-if="i === currentIndex" class="goal">{{ s.goal }}</div>
      </div>
    </li>
  </ol>
  <button
    v-if="canAdvance && currentIndex < stages.length"
    type="button"
    class="advance btn-secondary btn-sm"
    :disabled="busy || isLast()"
    :title="isLast() ? 'This is the last stage. Finish the interview when you are ready.' : ''"
    @click="emit('advance')"
  >
    {{ isLast() ? 'Last stage' : `Next stage: ${STAGE_TITLES[stages[currentIndex + 1]?.key] ?? ''} →` }}
  </button>
</template>

<style scoped>
/* Bento: pill rows like the Roadmap; done = cream dot, current = cream pill. */
.stepper {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.stepper li {
  display: flex;
  gap: 10px;
  align-items: flex-start;
  padding: 11px 16px;
  border-radius: 23px;
  background: rgba(255, 255, 255, 0.06);
  color: rgba(241, 230, 207, 0.7);
}
.stepper li.done {
  color: #f1e6cf;
}
.stepper li.current {
  background: #f1e6cf;
  color: #0a0a0b;
}
.dot {
  flex: none;
  display: inline-grid;
  place-items: center;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  border: 1.5px solid rgba(241, 230, 207, 0.6);
  box-sizing: border-box;
  font: 500 11px 'JetBrains Mono', monospace;
}
.done .dot {
  background: #f1e6cf;
  border-color: #f1e6cf;
  color: #0a0a0b;
}
.current .dot {
  background: #0a0a0b;
  border-color: #0a0a0b;
  color: #f1e6cf;
}
.title {
  font-weight: 600;
  font-size: 14px;
  line-height: 22px;
}
.goal {
  font-size: 13px;
  line-height: 1.5;
  margin-top: 2px;
  opacity: 0.8;
}
.advance {
  margin-top: 10px;
  width: 100%;
  text-transform: none;
  letter-spacing: 0.02em;
}
</style>
