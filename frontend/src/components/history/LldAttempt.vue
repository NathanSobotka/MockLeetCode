<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import { computed } from 'vue'
import { api } from '@/api/client'
import LldResult from '../lld/LldResult.vue'
import LldTranscript from '../lld/LldTranscript.vue'

/** One LLD interview: the graded result (read-only) and the full transcript. */
const props = defineProps<{ sessionId: number }>()
const { data, isLoading, error } = useQuery({
  queryKey: computed(() => ['lld-session', props.sessionId]),
  queryFn: () => api.lldSession(props.sessionId),
})
</script>

<template>
  <div class="attempt">
    <div v-if="isLoading" class="muted small">Loading interview…</div>
    <div v-else-if="error" class="error-box small">{{ (error as Error).message }}</div>
    <template v-else-if="data">
      <LldResult v-if="data.status !== 'in_progress'" :session="data" :finish="null" readonly />
      <p v-else class="muted small">
        Still in progress. <RouterLink :to="`/lld/${data.question.slug}`">Resume the interview →</RouterLink>
      </p>
      <details class="tx">
        <summary>Transcript ({{ data.messages.length }} messages)</summary>
        <LldTranscript :messages="data.messages" />
      </details>
    </template>
  </div>
</template>

<style scoped>
.small {
  font-size: 12px;
}
.tx {
  margin-top: 10px;
}
.tx summary {
  cursor: pointer;
  font-weight: 600;
  margin-bottom: 6px;
}
</style>
