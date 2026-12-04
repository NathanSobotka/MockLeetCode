<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import { onMounted } from 'vue'
import { api } from '@/api/client'

// Every page is a "Bento glass" page with its own header (components/bento/AppHeader.vue,
// or the hero card on the Dashboard), so the app shell is just the page plus the
// local-mode warning.

const { data: meta } = useQuery({ queryKey: ['meta'], queryFn: api.meta, staleTime: Infinity })

// Due dates and streaks use local calendar days: keep the backend's timezone in
// step with the browser's (only writes when it differs).
onMounted(async () => {
  try {
    const tz = Intl.DateTimeFormat().resolvedOptions().timeZone
    const s = await api.settings()
    if (tz && s.timezone !== tz) await api.patchSettings({ timezone: tz })
  } catch {
    /* backend down: the page shows its own error */
  }
})
</script>

<template>
  <div class="app">
    <main class="main">
      <RouterView />
    </main>
    <span
      v-if="meta?.sandbox_mode === 'local'"
      class="m local-pill"
      title="Code runs on this PC with time and memory limits only. Install Docker and set SANDBOX_MODE=docker for full isolation."
    >
      LOCAL MODE · NOT ISOLATED
    </span>
  </div>
</template>

<style scoped>
.local-pill {
  position: fixed;
  right: 16px;
  bottom: 16px;
  padding: 8px 14px;
  border-radius: 999px;
  background: rgba(200, 120, 78, 0.18);
  border: 1px solid rgba(200, 120, 78, 0.5);
  color: #c8784e;
  z-index: 50;
}
</style>
