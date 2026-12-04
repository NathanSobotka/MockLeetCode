<script setup lang="ts">
// The quality half of a debug / refactor / pattern Submit (Phases 9-11). The score starts as
// the measured part (lines changed / metrics / structure check) and becomes the combined
// score once the AI rubric review arrives.
import { computed } from 'vue'
import type { CodeMetrics, Quality } from '@/api/types'

const props = defineProps<{ quality: Quality }>()
const ROWS: [keyof CodeMetrics, string][] = [
  ['longest_function', 'Longest function (lines)'], ['max_nesting', 'Deepest nesting'], ['branches', 'Branches'],
  ['duplicate_lines', 'Duplicated lines'], ['short_names', 'One-letter names'],
]
const title = computed(() => ({ debug: 'FIX SCORE', refactor: 'REFACTOR SCORE', pattern: 'DESIGN SCORE' })[props.quality.type])
const reviewed = computed(() => props.quality.rubric_pct !== undefined)
function trend(b: number, a: number) {
  return a < b ? 'better' : a > b ? 'worse' : ''
}
</script>

<template>
  <div class="quality">
    <div class="head">
      <p class="m mu" style="margin: 0">{{ title }}</p>
      <div class="d big">{{ quality.score ?? '—' }}<span v-if="quality.score !== null" class="of">/100</span></div>
      <p class="m mu small">{{ quality.score === null ? 'PASS THE TESTS TO GET A SCORE' : reviewed ? 'MEASURED + AI REVIEW' : 'MEASURED · AI REVIEW BELOW ADDS TO IT' }}</p>
    </div>

    <div v-if="quality.type === 'debug'" class="body">
      <p class="line"><b>{{ quality.lines_changed }}</b> line{{ quality.lines_changed === 1 ? '' : 's' }} changed · the intended fix needs about <b>{{ quality.ideal_lines }}</b></p>
      <p class="mu small">{{ quality.note }}</p>
    </div>

    <table v-else-if="quality.type === 'refactor' && quality.before && quality.after" class="metrics">
      <thead><tr><th>Measure</th><th>Before</th><th>After</th></tr></thead>
      <tbody>
        <tr v-for="[k, label] in ROWS" :key="k">
          <td>{{ label }}</td>
          <td class="m">{{ quality.before[k] }}</td>
          <td class="m" :class="trend(quality.before[k], quality.after[k])">{{ quality.after[k] }}</td>
        </tr>
      </tbody>
    </table>

    <div v-else-if="quality.type === 'pattern'" class="body">
      <p v-if="quality.structure_ok" class="line">✓ The structure check found no problems.</p>
      <template v-else>
        <p class="line">The structure check found:</p>
        <ul><li v-for="(s, i) in quality.structure_issues" :key="i">{{ s }}</li></ul>
      </template>
    </div>
  </div>
</template>

<style scoped>
.quality {
  display: grid;
  grid-template-columns: 220px minmax(0, 1fr);
  gap: 24px;
  align-items: start;
}
.big {
  font-size: 72px;
}
.of {
  font-size: 28px;
  opacity: 0.6;
}
.small {
  font-size: 12px;
  margin: 0;
}
.line {
  margin: 0 0 6px;
  font-size: 15px;
}
.metrics {
  border-collapse: collapse;
  font-size: 13px;
}
.metrics th,
.metrics td {
  text-align: left;
  padding: 6px 14px 6px 0;
  border-bottom: 1px solid rgba(241, 230, 207, 0.12);
}
.better {
  color: #f1e6cf;
  font-weight: 700;
}
.worse {
  color: #c8784e;
  font-weight: 700;
}
@media (max-width: 1100px) {
  .quality {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
