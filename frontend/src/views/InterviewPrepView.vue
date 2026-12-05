<script setup lang="ts">
// Interview Prep: the coding questions most commonly reported in tech-company interviews
// (content/interview_prep.yaml), most common first. Each row says which companies the question
// is reported at, the first one being where it's asked most. Rows open the normal Workspace, so
// progress, reviews and your saved code are shared with the Problems list.
// Filters (company, difficulty) live in the URL query, like the Problems page, so they survive a
// reload and the back button.
import { useQuery } from '@tanstack/vue-query'
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '@/api/client'
import AppHeader from '@/components/bento/AppHeader.vue'
import GlassCard from '@/components/bento/GlassCard.vue'
import { DIFF_COLOR, listStatus, problemNumber } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const { data, isLoading, isError, error } = useQuery({ queryKey: ['interview-prep'], queryFn: api.interviewPrep })

// ---- filters (URL query)
const company = computed(() => (typeof route.query.company === 'string' ? route.query.company : null))
const difficulty = computed(() => (typeof route.query.difficulty === 'string' ? route.query.difficulty : null))
function setQuery(patch: Record<string, string | null>) {
  const query = { ...route.query, ...patch }
  for (const k of Object.keys(query)) if (query[k] === null) delete query[k]
  router.replace({ query })
}
const DIFFS = ['ALL', 'EASY', 'MEDIUM', 'HARD'] as const
const diffOn = (d: (typeof DIFFS)[number]) => (d === 'ALL' ? !difficulty.value : difficulty.value === d.toLowerCase())
const pickDiff = (d: (typeof DIFFS)[number]) => setQuery({ difficulty: d === 'ALL' ? null : d.toLowerCase() })
const pickCompany = (key: string) => setQuery({ company: company.value === key ? null : key })

// ---- data
const names = computed(() => Object.fromEntries((data.value?.companies ?? []).map((c) => [c.key, c.name])))
const isDone = (status: string) => status === 'solved' || status === 'mastered'
const rows = computed(() => (data.value?.items ?? [])
  .filter((p) => !company.value || p.companies.includes(company.value))
  .filter((p) => !difficulty.value || p.difficulty === difficulty.value)
  .map((p) => ({
    ...p,
    num: problemNumber(p.number),
    dc: DIFF_COLOR[p.difficulty],
    st: listStatus(p),
    tags: p.companies.map((key, i) => ({ key, name: names.value[key] ?? key, most: i === 0 })),
  })))
// Per company: listed questions and how many of them you've solved (the side card).
const companies = computed(() => (data.value?.companies ?? []).filter((c) => c.count).map((c) => {
  const mine = (data.value?.items ?? []).filter((p) => p.companies.includes(c.key))
  const solved = mine.filter((p) => isDone(p.status)).length
  return { ...c, solved, w: `${c.count ? Math.round((solved / c.count) * 100) : 0}%`, on: company.value === c.key }
}))
const headline = computed(() => {
  const items = data.value?.items ?? []
  return items.length ? `${items.length} QUESTIONS · ${items.filter((p) => isDone(p.status)).length} SOLVED` : ''
})
const filterLabel = computed(() => (company.value ? `ASKED AT ${(names.value[company.value] ?? company.value).toUpperCase()}` : 'ALL COMPANIES'))
</script>

<template>
  <div class="bento-page">
    <div class="bento-glow glow" aria-hidden="true"></div>
    <div class="bento-grid">
      <AppHeader />

      <GlassCard tone="tint" class="title-card span-3">
        <div>
          <p class="m mu" style="margin: 0 0 10px">{{ headline }}&nbsp;</p>
          <h1 class="d" style="margin: 0; font-size: 96px">INTERVIEW PREP.</h1>
          <p class="mu intro">The questions most often reported in tech interviews, most common first.
            Each one names the companies it's reported at; the highlighted one asks it most.</p>
        </div>
        <div role="group" aria-label="Filter by difficulty" class="pill-seg">
          <button v-for="f in DIFFS" :key="f" type="button" class="pill-seg-btn" :class="{ on: diffOn(f) }"
                  :aria-pressed="diffOn(f)" @click="pickDiff(f)">{{ f }}</button>
        </div>
      </GlassCard>

      <GlassCard tone="outline" class="companies">
        <h2 class="d" style="margin: 0; font-size: 36px">BY COMPANY</h2>
        <div class="clist" role="group" aria-label="Filter by company">
          <button v-for="c in companies" :key="c.key" type="button" class="crow" :class="{ on: c.on }" :aria-pressed="c.on"
                  :title="c.on ? `Show every company` : `Only questions reported at ${c.name}`" @click="pickCompany(c.key)">
            <span class="cname"><span>{{ c.name }}</span><span class="m lm">{{ c.solved }}/{{ c.count }}</span></span>
            <span class="ctrack"><span class="cfill" :style="{ width: c.w }"></span></span>
          </button>
        </div>
        <p class="m mu note">FROM PUBLIC INTERVIEW REPORTS. A STUDY GUIDE, NOT OFFICIAL DATA: QUESTION BANKS CHANGE.</p>
      </GlassCard>

      <GlassCard tone="dark" class="list-card span-3">
        <div class="list-head">
          <span class="m">{{ filterLabel }}</span>
          <span class="m mu">{{ rows.length }} SHOWN</span>
        </div>
        <p v-if="isError" class="msg" style="color: #c8784e">Could not load the list: {{ (error as Error)?.message }}</p>
        <p v-else-if="isLoading" class="m mu msg">LOADING…</p>
        <p v-else-if="!rows.length" class="mu msg">No questions match these filters.</p>
        <div v-if="rows.length" class="scroll rows" role="region" aria-label="Interview questions" tabindex="0">
          <RouterLink v-for="p in rows" :key="p.slug" :to="`/problems/${p.slug}`" class="pill-row prow">
            <span class="m mu rank" title="How commonly it's reported (1 = most)">#{{ p.rank }}</span>
            <span class="m mu" style="width: 36px">{{ p.num }}</span>
            <span class="ptitle">
              <span class="tline">{{ p.title }}<span v-if="p.starred" class="star" aria-label="starred"> ★</span></span>
              <span v-if="p.classic" class="m mu classic">ASKED AS: {{ p.classic.toUpperCase() }}</span>
            </span>
            <span class="tags">
              <span v-for="t in p.tags" :key="t.key" class="m tag" :class="{ most: t.most }"
                    :title="t.most ? `Asked most at ${t.name}` : `Also reported at ${t.name}`">{{ t.name.toUpperCase() }}</span>
            </span>
            <span class="m" style="width: 64px" :style="{ color: p.dc }">{{ p.difficulty.toUpperCase() }}</span>
            <span class="m pstatus" :style="{ color: p.st.color }">{{ p.st.text }}</span>
          </RouterLink>
        </div>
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
.title-card {
  grid-column: span 3;
  padding: 28px 30px;
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 20px;
}
.intro {
  margin: 12px 0 0;
  max-width: 560px;
  font-size: 13px;
  line-height: 1.5;
}
.companies {
  grid-row: span 2;
  padding: 24px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  align-self: start;
}
.clist {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.crow {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 8px 10px;
  min-height: 44px;
  border: 0;
  border-radius: 12px;
  background: transparent;
  color: #f1e6cf;
  font: 500 14px Inter, sans-serif;
  text-align: left;
  cursor: pointer;
}
.crow.on {
  background: rgba(241, 230, 207, 0.1);
}
.crow:focus-visible {
  outline: 2px solid #c8784e;
  outline-offset: 2px;
}
.cname {
  display: flex;
  justify-content: space-between;
}
.ctrack {
  height: 4px;
  border-radius: 999px;
  background: rgba(241, 230, 207, 0.12);
  overflow: hidden;
}
.cfill {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: #f1e6cf;
}
.note {
  margin: 0;
  line-height: 1.6;
}
.list-card {
  grid-column: span 3;
  padding: 22px 24px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.list-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0 18px 6px;
}
.msg {
  margin: 0;
  padding: 12px 18px;
}
.scroll {
  display: flex;
  flex-direction: column;
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-width: thin;
  scrollbar-color: rgba(241, 230, 207, 0.25) transparent;
  border-radius: 14px;
}
.scroll:focus-visible {
  outline: 2px solid #c8784e;
  outline-offset: 4px;
}
.rows {
  gap: 8px;
  max-height: max(320px, calc(100vh - 420px));
  padding-right: 6px;
}
.prow {
  min-height: 56px;
  padding: 8px 18px;
  color: #f1e6cf;
  text-decoration: none;
}
.rank {
  width: 34px;
}
.ptitle {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 3px;
}
.tline {
  font-size: 14px;
  font-weight: 500;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.classic {
  font-size: 10px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.star {
  color: #c8784e;
}
.tags {
  width: 300px;
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 4px;
}
.tag {
  padding: 3px 8px;
  border-radius: 999px;
  border: 1px solid rgba(241, 230, 207, 0.22);
  font-size: 10px;
  color: rgba(241, 230, 207, 0.75);
}
/* The company that asks it most. */
.tag.most {
  background: #c8784e;
  border-color: #c8784e;
  color: #0a0a0b;
}
.pstatus {
  width: 70px;
  text-align: right;
}
</style>
