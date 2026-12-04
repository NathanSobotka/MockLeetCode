<script setup lang="ts">
import type { Status } from '@/api/types'

defineProps<{ status: Status; due?: boolean }>()

const TITLE: Record<Status, string> = {
  new: 'Not attempted',
  attempted: 'Attempted',
  solved: 'Solved',
  mastered: 'Mastered',
}
</script>

<template>
  <span class="status" :class="status" :title="TITLE[status] + (due ? ', review due' : '')">
    <template v-if="status === 'mastered'">★</template>
    <template v-else-if="status === 'solved'">✓</template>
    <template v-else-if="status === 'attempted'">◐</template>
    <template v-else>·</template>
    <span v-if="due" class="due-dot" />
  </span>
</template>

<style scoped>
.status {
  display: inline-block;
  width: 20px;
  text-align: center;
  position: relative;
  color: var(--muted);
}
.solved {
  color: var(--pass);
}
.mastered {
  color: var(--medium);
}
.attempted {
  color: var(--warn);
}
.due-dot {
  position: absolute;
  top: 0;
  right: -2px;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--accent);
}
</style>
