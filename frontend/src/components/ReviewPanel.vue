<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ApiError, api } from '@/api/client'
import type { CodeReview, Quality } from '@/api/types'
import MarkdownView from './MarkdownView.vue'
import RubricView from './RubricView.vue'

/** AI code review for one accepted submission. Requested automatically once;
 * the backend caches it, so reopening costs nothing. */
const props = defineProps<{ submissionId: number }>()
/** A rubric review (debug/refactor/pattern) also returns the completed score. */
const emit = defineEmits<{ quality: [q: Quality] }>()

const review = ref<CodeReview | null>(null)
const loading = ref(false)
const error = ref<string | null>(null)

async function load(force = false) {
  loading.value = true
  error.value = null
  try {
    review.value = await api.review(props.submissionId, force)
    if (review.value.kind === 'rubric' && review.value.quality) emit('quality', review.value.quality)
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'Could not reach the server.'
  } finally {
    loading.value = false
  }
}

watch(
  () => props.submissionId,
  () => {
    review.value = null
    load()
  },
  { immediate: true },
)

const classic = computed(() => (review.value && review.value.kind !== 'rubric' ? review.value : null))
const rubric = computed(() => (review.value?.kind === 'rubric' ? review.value : null))

const RATING = {
  optimal: { icon: '✓', label: 'Optimal', cls: 'good' },
  near_optimal: { icon: '≈', label: 'Close to optimal', cls: 'mid' },
  suboptimal: { icon: '↓', label: 'Can be faster', cls: 'bad' },
} as const
const AREA: Record<string, string> = {
  efficiency: 'Efficiency',
  readability: 'Readability',
  naming: 'Naming',
  edge_cases: 'Edge cases',
  style: 'Style',
}
</script>

<template>
  <section class="review">
    <header class="head">
      <h4>AI code review</h4>
      <span class="muted small">Coaching only; the tests already decided correctness.</span>
      <span class="spacer" />
      <button v-if="review && !loading" class="small-btn" title="Ask for a fresh review (uses one AI request)" @click="load(true)">
        Regenerate
      </button>
    </header>

    <div v-if="loading" class="muted">Reviewing your code… (usually 10–30 s)</div>
    <div v-else-if="error" class="error-box">
      {{ error }}
      <button class="small-btn" @click="load()">Try again</button>
      <RouterLink to="/settings" class="ai-settings">AI settings →</RouterLink>
    </div>

    <RubricView v-else-if="rubric" :review="rubric" />
    <template v-else-if="classic">
      <p class="summary">{{ classic.summary }}</p>

      <div class="complexity">
        <span :class="RATING[classic.complexity.rating].cls" class="rating">
          {{ RATING[classic.complexity.rating].icon }} {{ RATING[classic.complexity.rating].label }}
        </span>
        <table>
          <thead><tr><th /><th>Time</th><th>Space</th></tr></thead>
          <tbody>
            <tr><td>Yours</td><td class="mono">{{ classic.complexity.your_time }}</td><td class="mono">{{ classic.complexity.your_space }}</td></tr>
            <tr><td>Best</td><td class="mono">{{ classic.complexity.best_time }}</td><td class="mono">{{ classic.complexity.best_space }}</td></tr>
          </tbody>
        </table>
        <MarkdownView :source="classic.complexity.explanation" class="small" />
      </div>

      <div v-if="classic.strengths.length">
        <h5>What you did well</h5>
        <ul>
          <li v-for="(s, i) in classic.strengths" :key="i"><MarkdownView :source="s" /></li>
        </ul>
      </div>

      <div v-if="classic.improvements.length">
        <h5>Improvements</h5>
        <ul>
          <li v-for="(x, i) in classic.improvements" :key="i">
            <span class="chip">{{ AREA[x.area] ?? x.area }}</span>
            <MarkdownView :source="`${x.issue} ${x.suggestion}`" />
          </li>
        </ul>
      </div>

      <div v-if="classic.better_approach.needed">
        <h5>A better approach</h5>
        <MarkdownView :source="classic.better_approach.idea" />
        <h5>Worked example</h5>
        <MarkdownView :source="classic.better_approach.worked_example" />
      </div>
    </template>
  </section>
</template>

<style scoped>
.review {
  margin-top: 14px;
  padding-top: 10px;
  border-top: 1px solid var(--border);
}
.head {
  display: flex;
  align-items: baseline;
  gap: 10px;
}
h4 {
  margin: 0;
}
h5 {
  margin: 12px 0 4px;
  font-size: 13px;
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
.summary {
  margin: 8px 0;
}
.complexity table {
  border-collapse: collapse;
  margin: 6px 0;
  font-variant-numeric: tabular-nums;
}
.complexity td,
.complexity th {
  padding: 2px 12px 2px 0;
  text-align: left;
}
.rating {
  font-weight: 600;
}
.good {
  color: var(--pass);
}
.mid {
  color: var(--warn);
}
.bad {
  color: var(--fail);
}
ul {
  margin: 0;
  padding-left: 18px;
}
li {
  margin: 4px 0;
}
li :deep(p) {
  margin: 0;
  display: inline;
}
</style>
