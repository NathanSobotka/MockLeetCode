<script setup lang="ts">
// What kind of practice this problem is (Phases 9-11), shown above the statement.
import { computed } from 'vue'
import type { ProblemDetail } from '@/api/types'

const props = defineProps<{ problem: ProblemDetail }>()
const primary = computed(() => props.problem.concepts.find((c) => c.primary) ?? props.problem.concepts[0])
const INFO = {
  debug: ['DEBUG', 'This program has a bug. Find it and fix it: the smaller and more focused your fix, the higher the score.'],
  refactor: ['REFACTOR', 'This code already works. Make it cleaner without changing what it does: the tests must still pass.'],
  pattern: ['DESIGN PATTERN', ''],
  sql: ['DATABASE · SQL', 'Write one SQL query (SQLite). Each test builds the tables below with its own rows, runs your query, and compares the rows you return.'],
} as const
const info = computed(() => (props.problem.mode === 'solve' ? null : INFO[props.problem.mode]))
const patternName = computed(() => (props.problem.pattern ?? '').replace(/-/g, ' '))
</script>

<template>
  <div v-if="info" class="mode-banner gi" role="note">
    <p class="m" style="margin: 0; color: #c8784e">{{ info[0] }}<template v-if="problem.mode === 'pattern'"> · {{ patternName.toUpperCase() }}</template></p>
    <p v-if="problem.mode !== 'pattern'" class="txt">{{ info[1] }}</p>
    <p v-else class="txt">Build this with the <b>{{ patternName }}</b> pattern. The tests check behaviour; the review checks the design.</p>
    <ul v-if="problem.refactor_goals.length" class="goals">
      <li v-for="g in problem.refactor_goals" :key="g">{{ g }}</li>
    </ul>
    <RouterLink v-if="primary" :to="`/learn/${primary.slug}`" class="m learn">LEARN: {{ primary.name.toUpperCase() }} →</RouterLink>
  </div>
</template>

<style scoped>
.mode-banner {
  padding: 14px 18px;
  border-radius: 20px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.txt {
  margin: 0;
  font-size: 13px;
  line-height: 1.5;
}
.goals {
  margin: 0;
  padding-left: 18px;
  font-size: 13px;
}
.learn {
  align-self: flex-start;
  padding: 8px 0;
  text-decoration: underline;
}
</style>
