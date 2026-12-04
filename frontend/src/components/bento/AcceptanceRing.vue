<script setup lang="ts">
// The 150x150 acceptance ring. Circumference of r=62 is 2*pi*62 = 389.6, so the value
// arc is pct * 3.896 long (68% -> 265), followed by a 390 gap.
import { computed } from 'vue'

const props = defineProps<{ pct: number | null; caption: string }>()
const dash = computed(() => `${Math.round((props.pct ?? 0) * 3.896)} 390`)
const label = computed(() => (props.pct === null ? 'No submissions yet' : `${props.pct} percent acceptance`))
</script>

<template>
  <div class="ring-wrap">
    <div class="ring">
      <svg width="150" height="150" viewBox="0 0 150 150" role="img" :aria-label="label">
        <circle cx="75" cy="75" r="62" fill="none" stroke="rgba(241,230,207,0.12)" stroke-width="12" />
        <circle v-if="pct" cx="75" cy="75" r="62" fill="none" stroke="#F1E6CF" stroke-width="12" stroke-linecap="round"
                :stroke-dasharray="dash" transform="rotate(-90 75 75)" />
      </svg>
      <div class="d value" aria-hidden="true">{{ pct === null ? '—' : `${pct}%` }}</div>
    </div>
    <p class="m lm caption">{{ caption }}</p>
  </div>
</template>

<style scoped>
.ring-wrap {
  display: contents;
}
.ring {
  position: relative;
  width: 150px;
  height: 150px;
}
.value {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 52px;
}
.caption {
  margin: 0;
}
</style>
