<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import { api } from '@/api/client'
import AppHeader from '@/components/bento/AppHeader.vue'
import GlassCard from '@/components/bento/GlassCard.vue'

/** The LLD interview questions with your history on each. No mockup: built from the same
 * Bento pieces as the Problems page (title card + pill rows). */
const { data, isLoading, error } = useQuery({ queryKey: ['lld-questions'], queryFn: api.lldQuestions })

const pct = (v: number | null) => (v == null ? '·' : `${Math.round(v * 100)}%`)
const day = (iso: string | null) =>
  iso ? new Date(`${iso}T00:00:00`).toLocaleDateString(undefined, { month: 'short', day: 'numeric' }).toUpperCase() : '·'
</script>

<template>
  <div class="bento-page">
    <div class="bento-glow glow" aria-hidden="true"></div>
    <div class="bento-grid">
      <AppHeader />

      <GlassCard tone="tint" class="title-card">
        <p class="m mu" style="margin: 0">LOW-LEVEL DESIGN · MOCK INTERVIEWS</p>
        <h1 class="d">DESIGN<br />INTERVIEWS.</h1>
        <p class="mu intro">
          An AI interviewer takes you through five stages: clarify, classes, relationships, patterns, and a
          surprise new requirement. Answer in text, code or a class diagram. At the end you're graded on a fixed
          rubric, and the question comes back for review based on how it went.
        </p>
      </GlassCard>

      <GlassCard tone="dark" class="list-card">
        <p v-if="isLoading" class="m mu">LOADING…</p>
        <p v-else-if="error" class="warn">{{ (error as Error).message }}</p>
        <p v-else-if="data && !data.length" class="mu">
          No questions loaded. Run <code>python -m app.content lld sync</code> in <code>backend/</code>.
        </p>
        <template v-else-if="data">
          <div class="m mu head" aria-hidden="true">
            <span class="c-title">QUESTION</span><span class="c-num">ATTEMPTS</span><span class="c-num">BEST RUBRIC</span>
            <span class="c-num">LAST STRUGGLE</span><span class="c-day">NEXT REVIEW</span><span class="c-act" />
          </div>
          <RouterLink v-for="q in data" :key="q.slug" :to="`/lld/${q.slug}`" class="pill-row qrow">
            <span class="c-title">
              <span class="qtitle">{{ q.title }}</span>
              <span class="m dtag">{{ q.difficulty.toUpperCase() }}</span>
              <span v-if="q.mastered" class="m mtag" title="Mastered">★ MASTERED</span>
            </span>
            <span class="m c-num"><span class="sr-only">attempts </span>{{ q.attempts }}</span>
            <span class="m c-num"><span class="sr-only">best rubric </span>{{ pct(q.best_rubric_pct) }}</span>
            <span class="m c-num"><span class="sr-only">last struggle </span>{{ q.last_struggle ?? '·' }}</span>
            <span class="m mu c-day"><span class="sr-only">next review </span>{{ day(q.next_review_day) }}</span>
            <span class="m c-act">{{ q.in_progress_session_id ? 'RESUME →' : q.attempts ? 'AGAIN →' : 'START →' }}</span>
          </RouterLink>
        </template>
      </GlassCard>
    </div>
  </div>
</template>

<style scoped>
.glow {
  background: radial-gradient(640px 520px at 22% 30%, rgba(109, 0, 26, 0.9), transparent 70%),
    radial-gradient(560px 460px at 82% 55%, rgba(109, 0, 26, 0.6), transparent 70%),
    radial-gradient(520px 320px at 60% 100%, rgba(241, 230, 207, 0.1), transparent 70%);
}
.title-card {
  padding: 32px 34px;
  display: flex;
  flex-direction: column;
  gap: 18px;
}
.title-card h1 {
  margin: 0;
  font-size: 72px;
}
.intro {
  margin: 0;
  font-size: 14px;
  line-height: 1.6;
}
.list-card {
  grid-column: span 3;
  padding: 24px 26px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.head,
.qrow {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 80px 100px 110px 100px 90px;
  align-items: center;
  gap: 12px;
}
.head {
  padding: 0 20px 4px;
}
.qrow {
  padding: 12px 20px;
  min-height: 52px;
  box-sizing: border-box;
}
.c-num {
  text-align: right;
}
.c-act {
  text-align: right;
  color: #c8784e;
}
.c-title {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}
.qtitle {
  font-size: 14px;
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.dtag,
.mtag {
  padding: 4px 10px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.08);
  flex-shrink: 0;
}
.mtag {
  background: rgba(241, 230, 207, 0.9);
  color: #0a0a0b;
}
.warn {
  color: #c8784e;
}
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}
code {
  font-family: 'JetBrains Mono', monospace;
}
@media (max-width: 1100px) {
  .title-card,
  .list-card {
    grid-column: 1 / -1;
  }
}
@media (max-width: 700px) {
  .title-card h1 {
    font-size: 56px;
  }
  .head {
    display: none;
  }
  /* Phones: title (and tags) on top, the numbers on one line beneath. */
  .qrow {
    grid-template-columns: repeat(3, minmax(0, 1fr));
    border-radius: 24px;
    row-gap: 6px;
  }
  .qrow .c-title {
    grid-column: 1 / -1;
    flex-wrap: wrap;
  }
  .qrow .c-num {
    text-align: left;
  }
  .qrow .c-num::before {
    color: rgba(241, 230, 207, 0.7);
  }
  .qrow .c-num:nth-child(2)::before { content: 'TRIES '; }
  .qrow .c-num:nth-child(3)::before { content: 'BEST '; }
  .qrow .c-num:nth-child(4)::before { content: 'STRUGGLE '; }
  .qrow .c-day {
    grid-column: span 2;
  }
}
</style>
