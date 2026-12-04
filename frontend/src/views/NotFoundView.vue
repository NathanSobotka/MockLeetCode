<script setup lang="ts">
import AppHeader from '@/components/bento/AppHeader.vue'
import GlassCard from '@/components/bento/GlassCard.vue'
</script>

<template>
  <div class="bento-page">
    <div class="bento-glow" aria-hidden="true"></div>
    <div class="bento-grid">
      <AppHeader />
      <GlassCard tone="tint" class="lost">
        <p class="m mu" style="margin: 0">404</p>
        <h1 class="d" style="margin: 0; font-size: 104px">PAGE NOT<br />FOUND.</h1>
        <RouterLink to="/problems" class="btn-primary" style="align-self: flex-start">Back to problems</RouterLink>
      </GlassCard>
    </div>
  </div>
</template>

<style scoped>
.lost {
  grid-column: span 2;
  padding: 32px 34px;
  display: flex;
  flex-direction: column;
  gap: 24px;
}
@media (max-width: 700px) {
  .lost h1 {
    font-size: 64px !important;
  }
}
</style>
