<script setup lang="ts">
import { computed } from 'vue'
import { useTooltip } from '@/composables/useTooltip'
import { niceMax } from './scale'

/** Single-series column chart: one hue, 4px rounded tops, 2px gaps, hover tooltip. */
const props = defineProps<{
  title: string
  points: { label: string; value: number; detail?: string }[]
  unit: string
  height?: number
}>()
const { tip, show, hide } = useTooltip()

const H = computed(() => props.height ?? 140)
const PAD = { top: 10, right: 8, bottom: 20, left: 32 }
const W = 460
const plotW = W - PAD.left - PAD.right
const plotH = computed(() => H.value - PAD.top - PAD.bottom)
const max = computed(() => niceMax(Math.max(0, ...props.points.map((p) => p.value))))
const slot = computed(() => plotW / Math.max(1, props.points.length))
const barW = computed(() => Math.max(4, slot.value - 2)) // 2px surface gap between bars
const y = (v: number) => PAD.top + plotH.value - (v / max.value) * plotH.value
const ticks = computed(() => [0, max.value / 2, max.value])

function barPath(i: number, v: number) {
  const x = PAD.left + i * slot.value + (slot.value - barW.value) / 2
  const top = y(v)
  const bottom = PAD.top + plotH.value
  const h = bottom - top
  if (h <= 0) return ''
  const r = Math.min(4, h, barW.value / 2) // rounded data end, square at the baseline
  return `M${x},${bottom} V${top + r} Q${x},${top} ${x + r},${top} H${x + barW.value - r} Q${x + barW.value},${top} ${x + barW.value},${top + r} V${bottom} Z`
}

function tipLines(p: { label: string; value: number; detail?: string }) {
  return [p.label, `${p.value} ${props.unit}`, ...(p.detail ? [p.detail] : [])]
}
</script>

<template>
  <figure class="viz-root chart">
    <figcaption>{{ title }}</figcaption>
    <svg :viewBox="`0 0 ${W} ${H}`" width="100%" role="img" :aria-label="title">
      <g v-for="t in ticks" :key="t">
        <line :x1="PAD.left" :x2="W - PAD.right" :y1="y(t)" :y2="y(t)" class="grid" />
        <text :x="PAD.left - 6" :y="y(t) + 3" class="tick" text-anchor="end">{{ Math.round(t) }}</text>
      </g>
      <g v-for="(p, i) in points" :key="p.label">
        <path :d="barPath(i, p.value)" class="bar" />
        <!-- Hit target: the whole column slot, taller than the bar -->
        <rect
          :x="PAD.left + i * slot"
          :y="PAD.top"
          :width="slot"
          :height="plotH"
          fill="transparent"
          tabindex="0"
          class="hit"
          @mouseenter="show($event, tipLines(p))"
          @mousemove="show($event, tipLines(p))"
          @focus="show($event, tipLines(p))"
          @mouseleave="hide"
          @blur="hide"
        />
        <text
          v-if="i === 0 || i === points.length - 1 || i % 4 === 0"
          :x="PAD.left + i * slot + slot / 2"
          :y="H - 6"
          class="tick"
          text-anchor="middle"
        >{{ p.label }}</text>
      </g>
    </svg>
    <div v-if="tip.visible" class="viz-tooltip" :style="{ left: tip.x + 'px', top: tip.y + 'px' }">
      <div v-for="(l, i) in tip.lines" :key="i" :class="{ strong: i === 0 }">{{ l }}</div>
    </div>
  </figure>
</template>

<style scoped>
@import './viz.css';
.chart {
  margin: 0;
}
figcaption {
  font-size: 13px;
  color: var(--viz-text);
  margin-bottom: 4px;
}
.grid {
  stroke: var(--viz-grid);
  stroke-width: 1;
}
.tick {
  fill: var(--viz-text-2);
  font-size: 10px;
  font-variant-numeric: tabular-nums;
}
.bar {
  fill: var(--viz-bar);
}
.hit {
  outline: none;
}
.hit:hover,
.hit:focus {
  fill: rgba(255, 255, 255, 0.04);
}
.strong {
  font-weight: 600;
}
</style>
