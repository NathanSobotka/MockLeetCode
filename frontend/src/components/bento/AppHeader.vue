<script setup lang="ts">
// Header bar used by every Bento page except the Dashboard (which puts the logo and
// nav inside its hero card).
import GlassCard from './GlassCard.vue'
import BentoNav from './BentoNav.vue'
</script>

<template>
  <GlassCard tone="dark" as="div" class="app-header">
    <RouterLink to="/" class="d logo">MOCKLEETCODE</RouterLink>
    <slot />
    <BentoNav />
  </GlassCard>
</template>

<style scoped>
.app-header {
  grid-column: 1 / -1;
  padding: 14px 18px 14px 28px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
}
.logo {
  font-size: 30px;
}
</style>
