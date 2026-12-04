<script setup lang="ts">
import { computed } from 'vue'
import type { LldFinishResult, LldSessionState } from '@/api/types'
import { RUBRIC_TITLES } from '@/lib/mermaidBlocks'
import DesignDoc from '../DesignDoc.vue'

/** What a finished interview looks like: score, per-category rubric with the
 * grader's reasons, strengths/improvements, and the reference design. */
const props = defineProps<{ session: LldSessionState; finish: LldFinishResult | null; readonly?: boolean }>()
const emit = defineEmits<{ restart: []; walkthrough: [] }>()

const grading = computed(() => props.session.result?.grading ?? null)
const pct = computed(() => props.session.result?.rubric_pct)
const nextReview = computed(() =>
  props.finish ? new Date(props.finish.next_review_at).toLocaleDateString(undefined, { weekday: 'short', month: 'short', day: 'numeric' }) : null,
)
</script>

<template>
  <section class="result">
    <header class="head">
      <b>{{ session.status === 'solved' ? 'Interview graded' : 'Gave up: recorded' }}</b>
      <span v-if="pct != null">Rubric <b>{{ Math.round(pct * 100) }}%</b></span>
      <span v-if="session.result?.struggle != null">Struggle <b>{{ session.result.struggle }}</b>/100</span>
      <span v-if="finish?.clean" class="clean">✓ clean</span>
      <span v-if="finish" class="muted">Next review {{ nextReview }} (in {{ finish.interval_days }} days)</span>
      <span class="spacer" />
      <template v-if="!readonly">
        <button v-if="session.status === 'gave_up'" class="primary" @click="emit('walkthrough')">Learn it step by step</button>
        <button @click="emit('restart')">Practise again</button>
      </template>
    </header>

    <template v-if="grading">
      <p class="summary">{{ grading.summary }}</p>
      <ul class="rubric" aria-label="Rubric scores">
        <li v-for="(v, cat) in grading.scores" :key="cat">
          <div class="row">
            <span class="cat">{{ RUBRIC_TITLES[cat] ?? cat }}</span>
            <span class="meter" role="meter" :aria-valuenow="v.score" aria-valuemin="0" aria-valuemax="4" :aria-label="`${RUBRIC_TITLES[cat] ?? cat}: ${v.score} of 4`">
              <span v-for="n in 4" :key="n" class="seg" :class="{ on: n <= v.score }" />
            </span>
            <span class="score">{{ v.score }}/4</span>
          </div>
          <div class="reason muted">{{ v.reason }}</div>
        </li>
      </ul>
      <div class="lists">
        <div>
          <h4>Strengths</h4>
          <ul><li v-for="s in grading.strengths" :key="s">{{ s }}</li></ul>
        </div>
        <div>
          <h4>To improve</h4>
          <ul><li v-for="s in grading.improvements" :key="s">{{ s }}</li></ul>
        </div>
      </div>
    </template>

    <details v-if="session.reference_design_md" class="reference" :open="!grading">
      <summary>Reference design</summary>
      <p class="muted small">One sound design, not the only one. Compare the responsibilities and the extension points, not the names.</p>
      <DesignDoc :source="session.reference_design_md" />
    </details>
  </section>
</template>

<style scoped>
.result {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.head {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  align-items: center;
}
.spacer {
  flex: 1;
}
.clean {
  color: #f1e6cf;
}
.summary {
  margin: 0;
}
.rubric {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.row {
  display: flex;
  align-items: center;
  gap: 10px;
}
.cat {
  width: 120px;
  font-weight: 600;
  font-size: 13px;
}
.meter {
  display: inline-flex;
  gap: 2px;
}
.seg {
  width: 28px;
  height: 8px;
  border-radius: 2px;
  background: var(--panel-2);
  border: 1px solid var(--border);
}
.seg.on {
  background: #f1e6cf;
  border-color: #f1e6cf;
}
.score {
  font-size: 12px;
  width: 30px;
}
.reason {
  font-size: 12px;
  margin-left: 130px;
}
.lists {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}
.lists h4 {
  margin: 0 0 4px;
}
.lists ul {
  margin: 0;
  padding-left: 18px;
  font-size: 13px;
}
.reference summary {
  cursor: pointer;
  font-weight: 600;
}
.small {
  font-size: 12px;
}
</style>
