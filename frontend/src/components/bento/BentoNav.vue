<script setup lang="ts">
// The pill navigation. "Active" is worked out here rather than by RouterLink's own
// classes, so that /problems/<slug> (the workspace) still highlights PROBLEMS.
import { useRoute } from 'vue-router'

const route = useRoute()
const ITEMS = [
  { label: 'Home', to: '/' },
  { label: 'Problems', to: '/problems' },
  { label: 'Interview Prep', to: '/interview-prep' },
  { label: 'LLD', to: '/lld' },
  { label: 'Roadmap', to: '/roadmap' },
  { label: 'Progress', to: '/progress' },
]

function isActive(to: string) {
  return to === '/' ? route.path === '/' : route.path === to || route.path.startsWith(to + '/')
}
</script>

<template>
  <nav class="bento-nav" aria-label="Main">
    <RouterLink v-for="it in ITEMS" :key="it.to" :to="it.to"
                :class="isActive(it.to) ? 'on' : 'mu'" :aria-current="isActive(it.to) ? 'page' : undefined">
      {{ it.label }}
    </RouterLink>
  </nav>
</template>

<style scoped>
.bento-nav {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-left: auto;
  padding: 4px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.07);
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.1em;
  text-transform: uppercase;
}
.bento-nav a {
  padding: 12px 14px;
  border-radius: 999px;
}
.bento-nav a.on {
  background: #f1e6cf;
  color: #0a0a0b;
}
.bento-nav a:focus-visible {
  outline: 2px solid #c8784e;
  outline-offset: 2px;
}
</style>

<style scoped>
/* Not in the mockups: on phones the four pills don't fit on one line, and a wrapped
   999px-radius strip looks like a blob, so it becomes a full-width 2x2 grid. */
@media (max-width: 700px) {
  .bento-nav {
    display: grid;
    grid-template-columns: 1fr 1fr;
    width: 100%;
    margin-left: 0;
    border-radius: 26px;
  }
  .bento-nav a {
    text-align: center;
  }
}
</style>
