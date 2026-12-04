<script setup lang="ts">
// Learn page (Phases 9-11): a concept's lesson (markdown from content/lessons) next to its
// practice problems, easiest first. Reached from the Roadmap's "Learn" button.
import { useQuery } from '@tanstack/vue-query'
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '@/api/client'
import AppHeader from '@/components/bento/AppHeader.vue'
import GlassCard from '@/components/bento/GlassCard.vue'
import MarkdownView from '@/components/MarkdownView.vue'
import { problemNumber } from '@/utils/format'

const route = useRoute()
const slug = computed(() => String(route.params.slug))
const { data, isLoading, error } = useQuery({
  queryKey: computed(() => ['concept', slug.value]),
  queryFn: () => api.concept(slug.value),
})
const TRACK_LABEL: Record<string, string> = {
  algorithms: 'ALGORITHMS', debugging: 'DEBUGGING', refactoring: 'REFACTORING', patterns: 'DESIGN PATTERNS',
}
const STATUS: Record<string, string> = { new: '', attempted: 'TRIED', solved: 'SOLVED', mastered: 'MASTERED' }
const roadmapLink = computed(() =>
  data.value && data.value.track !== 'algorithms' ? `/roadmap?track=${data.value.track}&c=${data.value.slug}` : `/roadmap?c=${slug.value}`)
</script>

<template>
  <div class="bento-page">
    <div class="bento-glow" aria-hidden="true"></div>
    <div class="bento-grid">
      <AppHeader />
      <GlassCard v-if="isLoading" tone="dark" class="wide"><p class="m mu">LOADING LESSON…</p></GlassCard>
      <GlassCard v-else-if="error" tone="tint" class="wide"><p>{{ (error as Error).message }}</p></GlassCard>
      <template v-else-if="data">
        <GlassCard tone="tint" class="title">
          <p class="m mu" style="margin: 0">{{ TRACK_LABEL[data.track] ?? data.track.toUpperCase() }} · LESSON</p>
          <h1 class="d" style="margin: 0; font-size: 72px">{{ data.name.toUpperCase() }}</h1>
          <p class="mu" style="margin: 0">{{ data.description }}</p>
          <RouterLink :to="roadmapLink" class="m mu back">← ROADMAP</RouterLink>
        </GlassCard>

        <GlassCard tone="dark" class="lesson">
          <MarkdownView v-if="data.lesson_md" :source="data.lesson_md" class="markdown" />
          <p v-else class="mu">No lesson for this concept yet: its problems are listed alongside.</p>
        </GlassCard>

        <GlassCard tone="inner" class="practice">
          <p class="m mu" style="margin: 0">PRACTICE · {{ data.problems.length }}</p>
          <p v-if="!data.problems.length" class="mu small">No problems for this concept yet.</p>
          <RouterLink v-for="p in data.problems" :key="p.slug" :to="`/problems/${p.slug}`" class="pill-row prow">
            <span class="m mu num">{{ problemNumber(p.number) }}</span>
            <span class="ptitle">{{ p.title }}</span>
            <span class="m mu">{{ STATUS[p.status] }}</span>
            <span class="m dtag">{{ p.difficulty.toUpperCase() }}</span>
          </RouterLink>
        </GlassCard>
      </template>
    </div>
  </div>
</template>

<style scoped>
.wide {
  grid-column: 1 / -1;
  padding: 28px;
}
.title {
  grid-column: 1 / -1;
  padding: 30px 34px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.back {
  align-self: flex-start;
  padding: 12px 0;
}
.lesson {
  grid-column: span 3;
  padding: 28px 36px;
  font-size: 15px;
  line-height: 1.6;
  min-width: 0;
}
.lesson :deep(h1) {
  font-family: 'Bebas Neue', Impact, sans-serif;
  font-weight: 400;
  font-size: 44px;
  margin: 0 0 12px;
}
.lesson :deep(h2) {
  margin-top: 26px;
  font-size: 20px;
}
.lesson :deep(table) {
  border-collapse: collapse;
  margin: 10px 0;
  font-size: 14px;
}
.lesson :deep(th),
.lesson :deep(td) {
  border: 1px solid rgba(241, 230, 207, 0.16);
  padding: 6px 10px;
  text-align: left;
}
.lesson :deep(pre) {
  padding: 12px 14px;
}
.practice {
  grid-column: span 1;
  padding: 22px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-self: start;
}
.prow {
  padding: 10px 14px;
  gap: 10px;
  font-size: 13px;
}
.ptitle {
  flex: 1;
  font-weight: 600;
}
.dtag {
  font-size: 10px;
}
.small {
  font-size: 13px;
}
@media (max-width: 1100px) {
  .lesson,
  .practice {
    grid-column: 1 / -1;
  }
}
</style>
