<script setup lang="ts">
// One of the four "Bento glass" surfaces from the mockups. The visual rules live in the
// global .gd/.gt/.gl/.gi classes (copied verbatim from the mockup <helmet>), so a card
// renders exactly the same CSS whether it is a <section>, an <a> or a router link.
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

const props = withDefaults(defineProps<{
  tone?: 'dark' | 'tint' | 'outline' | 'inner'
  as?: 'section' | 'div' | 'a' | 'router-link'
}>(), { tone: 'dark', as: 'section' })

const TONE = { dark: 'gd', tint: 'gt', outline: 'gl', inner: 'gi' } as const
const tag = computed(() => (props.as === 'router-link' ? RouterLink : props.as))
</script>

<template>
  <component :is="tag" :class="TONE[tone]"><slot /></component>
</template>
