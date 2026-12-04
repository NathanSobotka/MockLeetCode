<script setup lang="ts">
// Rubric review for debug / refactor / pattern submissions (Phases 9-11): each category
// scored 0-4 with a reason, like the LLD grader, plus strengths and improvements.
import type { RubricReview } from '@/api/types'
import MarkdownView from './MarkdownView.vue'

defineProps<{ review: Omit<RubricReview, 'submission_id' | 'model' | 'created_at'>; compact?: boolean }>()
const label = (k: string) => k.replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase())
</script>

<template>
  <div class="rubric-view">
    <p class="summary">{{ review.summary }}</p>
    <ul class="scores" aria-label="Rubric scores">
      <li v-for="(desc, key) in review.categories" :key="key">
        <span class="cat" :title="desc">{{ label(String(key)) }}</span>
        <span class="pips" role="img" :aria-label="`${review.scores[key]?.score ?? 0} out of 4`">
          <span v-for="n in 4" :key="n" :class="{ on: n <= (review.scores[key]?.score ?? 0) }"></span>
        </span>
        <span v-if="!compact" class="reason small">{{ review.scores[key]?.reason }}</span>
      </li>
    </ul>
    <template v-if="!compact">
      <div v-if="review.strengths.length">
        <h5>What you did well</h5>
        <ul><li v-for="(s, i) in review.strengths" :key="i"><MarkdownView :source="s" /></li></ul>
      </div>
      <div v-if="review.improvements.length">
        <h5>Improvements</h5>
        <ul><li v-for="(s, i) in review.improvements" :key="i"><MarkdownView :source="s" /></li></ul>
      </div>
    </template>
  </div>
</template>

<style scoped>
.scores {
  list-style: none;
  margin: 8px 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.scores li {
  display: grid;
  grid-template-columns: 140px auto;
  gap: 4px 12px;
  align-items: center;
}
.reason {
  grid-column: 1 / -1;
  color: rgba(241, 230, 207, 0.7);
}
.cat {
  font-weight: 600;
  font-size: 13px;
}
.pips {
  display: inline-flex;
  gap: 4px;
}
.pips span {
  width: 18px;
  height: 8px;
  border-radius: 999px;
  background: rgba(241, 230, 207, 0.15);
}
.pips span.on {
  background: #f1e6cf;
}
h5 {
  margin: 12px 0 4px;
  font-size: 13px;
}
.small {
  font-size: 13px;
}
</style>
