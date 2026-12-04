<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '@/api/client'
import type { RoadmapConcept, Track } from '@/api/types'
import AppHeader from '@/components/bento/AppHeader.vue'
import GlassCard from '@/components/bento/GlassCard.vue'

/** Concepts by tier (foundation -> core -> advanced), in prerequisite order.
 * Click a concept to see its progress, prerequisites and a Practice link.
 * The selection lives in the URL (?c=slug) so it survives reloads. */
const route = useRoute()
const router = useRouter()
// Practice tracks (Phases 9-11): algorithms, debugging, refactoring, design patterns.
// The track lives in the URL (?track=) like the selection.
const TRACKS: { key: Track; label: string; mode: string }[] = [
  { key: 'algorithms', label: 'Algorithms', mode: 'solve' },
  { key: 'debugging', label: 'Debugging', mode: 'debug' },
  { key: 'refactoring', label: 'Refactoring', mode: 'refactor' },
  { key: 'patterns', label: 'Design patterns', mode: 'pattern' },
  { key: 'databases', label: 'Databases', mode: 'sql' },
]
const track = computed<Track>(() => {
  const t = route.query.track
  return TRACKS.some((x) => x.key === t) ? (t as Track) : 'algorithms'
})
const { data, isLoading, error } = useQuery({
  queryKey: computed(() => ['roadmap', track.value]),
  queryFn: () => api.roadmap(track.value),
})
function setTrack(t: Track) {
  selectedSlug.value = undefined
  router.replace({ query: t === 'algorithms' ? {} : { track: t } })
}
const trackMode = computed(() => TRACKS.find((x) => x.key === track.value)?.mode ?? 'solve')
const trackStats = (t: Track) => data.value?.tracks?.find((x) => x.track === t)

const all = computed<RoadmapConcept[]>(() => data.value?.tiers.flatMap((t) => t.concepts) ?? [])
const bySlug = computed(() => new Map(all.value.map((c) => [c.slug, c])))

/** Default: the most useful concept to look at (weak, then in progress, then ready). */
function defaultPick(): string | undefined {
  for (const s of ['weak', 'in_progress', 'available'] as const) {
    const c = all.value.find((x) => x.status === s)
    if (c) return c.slug
  }
  return all.value[0]?.slug
}

const selectedSlug = ref<string | undefined>(typeof route.query.c === 'string' ? route.query.c : undefined)
watch(all, () => {
  if (!selectedSlug.value || !bySlug.value.has(selectedSlug.value)) selectedSlug.value = defaultPick()
})
const selected = computed(() => (selectedSlug.value ? bySlug.value.get(selectedSlug.value) : undefined))

function pick(slug: string) {
  selectedSlug.value = slug
  router.replace({ query: { ...route.query, c: slug } })
}

const TIER_NAMES: Record<string, string> = { foundation: 'Foundation', core: 'Core', advanced: 'Advanced' }
// One glass tone per tier, as in AppRoadmap.dc.html (dark, burgundy tint, outline).
const TIER_TONE: Record<string, 'dark' | 'tint' | 'outline'> = { foundation: 'dark', core: 'tint', advanced: 'outline' }

// The mockup's three dot states. Weak counts as in progress (copper); locked and
// available are both "not started" (hollow). The full status is in the pill's text for
// screen readers and in the selected card.
const STATUS_LABEL: Record<RoadmapConcept['status'], string> = {
  mastered: 'Mastered', in_progress: 'In progress', weak: 'Weak', available: 'Not started', locked: 'Locked',
}
function dotStyle(c: RoadmapConcept) {
  if (c.slug === selectedSlug.value) return { background: 'currentColor' }
  if (c.status === 'mastered') return { background: '#F1E6CF' }
  if (c.status === 'in_progress' || c.status === 'weak') return { background: '#C8784E' }
  return { border: '1.5px solid rgba(241,230,207,0.6)', boxSizing: 'border-box' as const }
}
const pct = (c: RoadmapConcept) => (c.problem_count ? Math.round((c.solved_count / c.problem_count) * 100) : 0)
const prereqNames = computed(() => (selected.value?.prereqs ?? []).map((s) => bySlug.value.get(s)?.name ?? s))
</script>

<template>
  <div class="bento-page">
    <div class="bento-glow glow" aria-hidden="true"></div>
    <div class="bento-grid">
      <AppHeader />

      <GlassCard v-if="isLoading" tone="dark" class="span-3 msg"><p class="m mu">LOADING ROADMAP…</p></GlassCard>
      <GlassCard v-else-if="error" tone="tint" class="span-3 msg"><p>{{ (error as Error).message }}</p></GlassCard>

      <template v-else-if="data">
        <GlassCard v-for="t in data.tiers" :key="t.tier" :tone="TIER_TONE[t.tier] ?? 'dark'" class="tier"
                   :aria-label="TIER_NAMES[t.tier] ?? t.tier">
          <div class="thead">
            <h2 class="d">{{ (TIER_NAMES[t.tier] ?? t.tier).toUpperCase() }}</h2>
            <span class="m mu count" :title="`${t.solved} of ${t.total} problems solved · ${t.mastered} of ${t.concepts.length} concepts mastered`">{{ t.solved }}/{{ t.total }}</span>
          </div>
          <button
            v-for="c in t.concepts"
            :key="c.slug"
            type="button"
            class="pill"
            :class="[c.status, { on: c.slug === selectedSlug }]"
            :aria-pressed="c.slug === selectedSlug"
            @click="pick(c.slug)"
          >
            <span aria-hidden="true" class="dot" :style="dotStyle(c)"></span>
            <span class="name">{{ c.name }}<span class="sr-only">{{ STATUS_LABEL[c.status] }}</span></span>
            <span class="m n">{{ c.solved_count }}/{{ c.problem_count }}</span>
          </button>
        </GlassCard>

        <GlassCard v-if="selected" tone="tint" class="detail" aria-live="polite">
          <p class="m mu" style="margin: 0">{{ (TIER_NAMES[selected.tier] ?? selected.tier).toUpperCase() }} · SELECTED</p>
          <h2 class="d">{{ selected.name.toUpperCase() }}</h2>
          <div>
            <div class="mhead"><span class="m mu">SOLVED</span><span class="m">{{ selected.solved_count }} / {{ selected.problem_count }}</span></div>
            <div class="bar-track track" role="progressbar" :aria-valuenow="pct(selected)" aria-valuemin="0" aria-valuemax="100" :aria-label="`${selected.name} solved`">
              <div class="bar-fill" :style="{ width: pct(selected) + '%' }"></div>
            </div>
          </div>
          <p v-if="selected.tagged_count && selected.tagged_count > selected.problem_count" class="mu tagged">
            {{ selected.problem_count }} problems have {{ selected.name }} as their main concept (that's what the tier
            counts add up). {{ selected.tagged_count }} use it in all; Practice lists every one of them.
          </p>
          <p class="m mu" style="margin: 0">STATUS · {{ STATUS_LABEL[selected.status].toUpperCase() }}</p>
          <dl class="facts">
            <div><dt class="m mu">SCORE</dt><dd class="m">{{ selected.score == null ? '—' : Math.round(selected.score) + ' / 100' }}</dd></div>
            <div><dt class="m mu">ATTEMPTS</dt><dd class="m">{{ selected.attempts }}</dd></div>
            <div><dt class="m mu">CLEAN DAYS</dt><dd class="m">{{ selected.clean_day_streak }} / 3</dd></div>
            <div><dt class="m mu">NEEDS</dt><dd class="m">{{ prereqNames.length ? prereqNames.join(', ') : 'nothing' }}</dd></div>
          </dl>
          <p v-if="selected.status === 'locked'" class="mu note">Practice the prerequisites first. You can still open its problems.</p>
          <div class="actions">
            <RouterLink class="btn-primary practice"
                        :to="{ path: '/problems', query: trackMode === 'solve' ? { concept: selected.slug } : { concept: selected.slug, mode: trackMode } }"
                        :aria-label="`Practice ${selected.name}`">Practice</RouterLink>
            <RouterLink v-if="selected.has_lesson" class="btn-secondary practice" :to="`/learn/${selected.slug}`"
                        :aria-label="`Learn ${selected.name}`">Learn</RouterLink>
          </div>
        </GlassCard>

        <GlassCard tone="dark" class="key">
          <span class="m mu">KEY</span>
          <span class="m k"><span class="dot" style="background: #f1e6cf"></span>MASTERED</span>
          <span class="m k"><span class="dot" style="background: #c8784e"></span>IN PROGRESS</span>
          <span class="m k"><span class="dot" style="border: 1.5px solid rgba(241, 230, 207, 0.6); box-sizing: border-box"></span>NOT STARTED</span>
          <span class="m mu" style="margin-left: auto" title="A concept is mastered after clean solves on three different days in a row">PREREQUISITES UNLOCK LEFT → RIGHT</span>
        </GlassCard>

        <GlassCard tone="dark" class="tracks-card">
          <span class="m mu">TRACKS</span>
          <div role="group" aria-label="Roadmap track" class="track-btns">
            <button v-for="t in TRACKS" :key="t.key" type="button" class="m track-btn" :class="{ on: track === t.key }"
                    :aria-pressed="track === t.key" @click="setTrack(t.key)">
              {{ t.label.toUpperCase() }}
              <span v-if="trackStats(t.key)" class="mu">{{ trackStats(t.key)!.solved }}/{{ trackStats(t.key)!.total }}</span>
            </button>
          </div>
        </GlassCard>
      </template>
    </div>
  </div>
</template>

<style scoped>
.tracks-card {
  grid-column: 1 / -1;
  display: flex;
  align-items: center;
  gap: 18px;
  padding: 14px 24px;
}
.track-btns {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.track-btn {
  min-height: 44px;
  padding: 0 18px;
  border-radius: 999px;
  border: 1px solid rgba(241, 230, 207, 0.16);
  background: rgba(255, 255, 255, 0.06);
  color: #f1e6cf;
  cursor: pointer;
  display: inline-flex;
  gap: 8px;
  align-items: center;
}
.track-btn.on {
  background: #f1e6cf;
  color: #0a0a0b;
}
.track-btn.on .mu {
  color: #0a0a0b;
}
.track-btn:focus-visible {
  outline: 2px solid #c8784e;
  outline-offset: 2px;
}
.actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}
.glow {
  background: radial-gradient(640px 520px at 25% 40%, rgba(109, 0, 26, 0.95), transparent 70%),
    radial-gradient(560px 460px at 80% 45%, rgba(109, 0, 26, 0.65), transparent 70%),
    radial-gradient(520px 320px at 50% 100%, rgba(241, 230, 207, 0.12), transparent 70%);
}
.msg {
  padding: 24px;
}
.tagged {
  margin: 0;
  font-size: 12px;
  line-height: 1.5;
}
.tier {
  padding: 24px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.thead {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: 8px;
}
.thead h2 {
  margin: 0;
  font-size: 40px;
}
.pill {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  min-height: 46px;
  padding: 0 18px;
  border: 0;
  border-radius: 999px;
  cursor: pointer;
  font: 500 14px Inter, sans-serif;
  text-align: left;
  box-sizing: border-box;
  background: rgba(255, 255, 255, 0.07);
  color: #f1e6cf;
}
.pill.on {
  background: #f1e6cf;
  color: #0a0a0b;
}
.pill:focus-visible {
  outline: 2px solid #c8784e;
  outline-offset: 2px;
}
.dot {
  width: 10px;
  height: 10px;
  border-radius: 999px;
  flex-shrink: 0;
}
.name {
  flex: 1;
}
.n {
  opacity: 0.75;
}
.detail {
  padding: 28px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.detail h2 {
  margin: 0;
  font-size: 64px;
}
.mhead {
  display: flex;
  justify-content: space-between;
  margin-bottom: 8px;
}
.track {
  height: 10px;
}
.facts {
  margin: 0;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px 12px;
}
.facts dd {
  margin: 4px 0 0;
  overflow-wrap: anywhere;
}
.note {
  margin: 0;
  font-size: 13px;
  line-height: 1.6;
}
.practice {
  margin-top: auto;
  align-self: flex-start;
}
.key {
  grid-column: 1 / -1;
  padding: 20px 26px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 22px;
}
.k {
  display: flex;
  align-items: center;
  gap: 8px;
}
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}
</style>
