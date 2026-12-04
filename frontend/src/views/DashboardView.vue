<script setup lang="ts">
// Dashboard: port of docs/design/bento/AppDashboard.dc.html. Every inline style in the
// mockup is reproduced in the scoped CSS below; the mockup's renderVals() rules
// (bar heights, highlight colour, OVERDUE colour) are the computed properties here.
import { useQuery } from '@tanstack/vue-query'
import { computed } from 'vue'
import { api } from '@/api/client'
import type { DueReview } from '@/api/types'
import AcceptanceRing from '@/components/bento/AcceptanceRing.vue'
import BentoNav from '@/components/bento/BentoNav.vue'
import GlassCard from '@/components/bento/GlassCard.vue'

const { data, isLoading, isError, error } = useQuery({ queryKey: ['dashboard'], queryFn: api.dashboard })

const pad = (n: number, w = 2) => String(n).padStart(w, '0')
const DAYS = ['SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT']
const NUMBER_WORDS = ['No', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine']

// "WED 03.12 · SESSION 27": the user's local date (from the backend) and how many sittings so far.
const specLine = computed(() => {
  if (!data.value) return ''
  const [y, mo, d] = data.value.today.split('-').map(Number)
  const day = DAYS[new Date(y, mo - 1, d).getDay()]
  return `${day} ${pad(d)}.${pad(mo)} · SESSION ${data.value.sessions_total + 1}`
})

// The problem "Continue" opens: the unfinished one first, else the recommendation.
const target = computed(() => data.value?.resume ?? data.value?.recommended ?? null)
const focusName = computed(() => {
  const c = data.value?.resume?.concept ?? data.value?.recommended?.concept ?? data.value?.weak_concepts[0] ?? null
  return c ? c.name.toUpperCase() : 'PRACTICE'
})
const when = new Date().getHours() >= 17 ? 'TONIGHT' : 'TODAY'

const blurb = computed(() => {
  const d = data.value
  if (!d) return ''
  const n = d.due_reviews.length
  const verb = d.resume ? 'finish' : 'start'
  const t = target.value
  if (!t && !n) return 'Everything open is solved or waiting for its review day. Pick any problem to keep going.'
  if (!t) return `${n === 1 ? 'One review' : `${NUMBER_WORDS[n] ?? n} reviews`} due today.`
  if (!n) return `${verb === 'finish' ? 'Finish' : 'Start'} ${t.title}.`
  return `${n === 1 ? 'One review' : `${NUMBER_WORDS[n] ?? n} reviews`} to warm up, then ${verb} ${t.title}.`
})

const continueTo = computed(() => {
  if (target.value) return `/problems/${target.value.slug}`
  const r = data.value?.due_reviews[0]
  return r ? reviewLink(r) : '/problems'
})

// Minutes card: bar height = round(minutes / max * 110)px; the busiest day is cream.
const week = computed(() => {
  const days = data.value?.week_minutes ?? []
  const max = Math.max(0, ...days.map((d) => d.minutes))
  const hi = max > 0 ? days.findIndex((d) => d.minutes === max) : days.length - 1
  return days.map((d, i) => ({
    ...d,
    h: `${Math.max(8, max ? Math.round((d.minutes / max) * 110) : 0)}px`,
    c: i === hi ? '#F1E6CF' : 'rgba(241,230,207,0.32)',
  }))
})
const weekHours = computed(() => (week.value.reduce((s, d) => s + d.minutes, 0) / 60).toFixed(1))
const weekLabel = computed(() => week.value.map((d) => `${d.date}: ${d.minutes} min`).join(', '))

function reviewLink(r: DueReview) {
  return r.item_type === 'lld' ? `/lld/${r.slug}` : `/problems/${r.slug}`
}
const reviews = computed(() => (data.value?.due_reviews ?? []).slice(0, 3).map((r) => ({
  ...r,
  when: r.days_overdue > 0 ? 'OVERDUE' : 'TODAY',
  c: r.days_overdue > 0 ? '#C8784E' : 'rgba(241,230,207,0.7)',
})))
const moreReviews = computed(() => Math.max(0, (data.value?.due_reviews.length ?? 0) - 3))
</script>

<template>
  <div class="bento-page">
    <div class="bento-glow glow" aria-hidden="true"></div>

    <div v-if="isLoading" class="bento-grid"><p class="m mu state">LOADING…</p></div>
    <div v-else-if="isError" class="bento-grid">
      <GlassCard tone="tint" class="state-card">
        <p class="m mu" style="margin: 0">COULD NOT LOAD THE DASHBOARD</p>
        <p style="margin: 0">{{ (error as Error)?.message }}</p>
      </GlassCard>
    </div>

    <div v-else-if="data" class="bento-grid dash">
      <GlassCard tone="dark" class="hero">
        <header class="hero-head">
          <div class="d logo">MOCKLEETCODE</div>
          <BentoNav />
        </header>
        <div>
          <p class="m mu" style="margin: 0 0 12px">{{ specLine }}</p>
          <h1 class="d hero-title">{{ when }}:<br />{{ focusName }}.</h1>
          <p class="mu hero-blurb">{{ blurb }}</p>
          <RouterLink :to="continueTo" class="btn-primary">Continue</RouterLink>
        </div>
      </GlassCard>

      <GlassCard tone="tint" as="router-link" to="/progress" class="stat">
        <p class="m mu" style="margin: 0">SOLVED</p>
        <div class="d big">{{ data.progress.solved }}<span class="of">/{{ data.progress.total }}</span></div>
        <p class="m mu" style="margin: 0">
          {{ data.progress.by_difficulty.easy.solved }} EASY · {{ data.progress.by_difficulty.medium.solved }} MED ·
          {{ data.progress.by_difficulty.hard.solved }} HARD
        </p>
      </GlassCard>

      <GlassCard tone="outline" class="ring-card">
        <AcceptanceRing :pct="data.acceptance.pct" caption="ACCEPTANCE" />
      </GlassCard>

      <GlassCard tone="inner" class="stat">
        <p class="m mu" style="margin: 0">STREAK</p>
        <div class="d big">{{ pad(data.streak.current) }}<span class="days">{{ data.streak.current === 1 ? ' DAY' : ' DAYS' }}</span></div>
        <p class="m mu" style="margin: 0">BEST {{ pad(data.streak.longest) }}</p>
      </GlassCard>

      <GlassCard tone="tint" class="stat">
        <p class="m mu" style="margin: 0">MINUTES · {{ weekHours }}H</p>
        <div class="bars" role="img" :aria-label="`Minutes practiced, last 7 days: ${weekLabel}`">
          <div v-for="d in week" :key="d.date" class="bar" :style="{ height: d.h, background: d.c }"
               :title="`${d.date}: ${d.minutes} min`"></div>
        </div>
      </GlassCard>

      <GlassCard tone="dark" class="list-card">
        <div class="list-head">
          <p class="m mu" style="margin: 0">UP NEXT</p>
          <RouterLink to="/problems" class="m" style="padding: 8px 0">ALL PROBLEMS →</RouterLink>
        </div>
        <RouterLink v-for="p in data.up_next" :key="p.slug" :to="`/problems/${p.slug}`" class="pill-row">
          <span class="m mu">{{ p.number === null ? '—' : pad(p.number, 4) }}</span>
          <span class="row-title">{{ p.title }}</span>
          <span class="m" style="color: #c8784e">{{ p.difficulty.toUpperCase() }}</span>
        </RouterLink>
        <p v-if="!data.up_next.length" class="mu empty">Nothing queued: every open problem is solved or waiting for review.</p>
      </GlassCard>

      <GlassCard tone="outline" class="list-card">
        <div class="list-head">
          <h2 class="d" style="margin: 0; font-size: 40px">REVIEW</h2>
          <RouterLink v-if="data.due_reviews.length" :to="reviewLink(data.due_reviews[0])" class="btn-primary btn-sm">Start review</RouterLink>
        </div>
        <RouterLink v-for="r in reviews" :key="r.review_item_id" :to="reviewLink(r)" class="pill-row review-row">
          <span class="review-title">{{ r.title }}<span v-if="r.item_type === 'lld'" class="m mu"> · LLD</span></span>
          <span class="m" :style="{ color: r.c }">{{ r.when }}</span>
        </RouterLink>
        <p v-if="moreReviews" class="m mu" style="margin: 0; padding: 0 18px">+{{ moreReviews }} MORE DUE</p>
        <p v-if="!data.due_reviews.length" class="mu empty">Nothing due today. Reviews show up on the day they're scheduled.</p>
      </GlassCard>
    </div>
  </div>
</template>

<style scoped>
.glow {
  background: radial-gradient(640px 520px at 25% 30%, rgba(109, 0, 26, 0.95), transparent 70%),
    radial-gradient(560px 460px at 80% 45%, rgba(109, 0, 26, 0.65), transparent 70%),
    radial-gradient(520px 320px at 70% 100%, rgba(241, 230, 207, 0.12), transparent 70%);
}
.dash {
  grid-auto-rows: minmax(200px, auto);
}
.state {
  margin: 0;
}
.state-card {
  grid-column: span 2;
  padding: 24px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.hero {
  grid-column: span 2;
  grid-row: span 2;
  padding: 30px 34px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 24px;
}
.hero-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
}
.logo {
  font-size: 30px;
}
.hero-title {
  margin: 0 0 20px;
  font-size: 124px;
}
.hero-blurb {
  margin: 0 0 20px;
  max-width: 380px;
  font-size: 15px;
  line-height: 1.6;
}
.stat {
  padding: 24px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}
.big {
  font-size: 104px;
}
.of {
  font-size: 44px;
  opacity: 0.7;
}
.days {
  font-size: 36px;
  opacity: 0.7;
}
.ring-card {
  padding: 24px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
}
.bars {
  display: flex;
  align-items: flex-end;
  gap: 8px;
  height: 110px;
}
.bar {
  flex: 1;
  border-radius: 999px;
}
.list-card {
  grid-column: span 2;
  padding: 24px 26px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.list-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 4px;
}
.row-title {
  flex: 1;
  font-size: 14px;
  font-weight: 500;
}
.review-row {
  justify-content: space-between;
}
.review-title {
  font-size: 14px;
  font-weight: 600;
}
.empty {
  margin: 0;
  padding: 0 18px;
  font-size: 14px;
}
@media (max-width: 700px) {
  .hero-title {
    font-size: clamp(64px, 14vw, 132px);
  }
  .big {
    font-size: clamp(64px, 18vw, 104px);
  }
}
</style>
