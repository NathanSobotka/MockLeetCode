<script setup lang="ts">
import { computed, ref } from 'vue'
import { useTooltip } from '@/composables/useTooltip'
import { nearestIndex } from './scale'

/** Single-series line on a fixed 0..max scale (scores are 0-100).
 * x is the attempt order, not time: several attempts on one day stay readable.
 * 2px line, 8px markers, crosshair + tooltip on hover, recessive grid.
 * `compact` is the small-multiple variant (no y labels, shorter). */
const props = withDefaults(
  defineProps<{
    title: string
    points: { label: string; value: number; detail?: string }[]
    unit?: string
    max?: number
    compact?: boolean
    subtitle?: string
  }>(),
  { unit: '', max: 100, compact: false, subtitle: '' },
)
const { tip, show, hide } = useTooltip()

const W = computed(() => (props.compact ? 220 : 460))
const H = computed(() => (props.compact ? 70 : 150))
const PAD = computed(() => (props.compact ? { top: 6, right: 6, bottom: 6, left: 6 } : { top: 10, right: 10, bottom: 20, left: 32 }))
const plotW = computed(() => W.value - PAD.value.left - PAD.value.right)
const plotH = computed(() => H.value - PAD.value.top - PAD.value.bottom)

const xs = computed(() => {
  const n = props.points.length
  return props.points.map((_, i) => PAD.value.left + (n === 1 ? plotW.value / 2 : (i / (n - 1)) * plotW.value))
})
const y = (v: number) => PAD.value.top + plotH.value - (Math.max(0, Math.min(v, props.max)) / props.max) * plotH.value
const path = computed(() => props.points.map((p, i) => `${i ? 'L' : 'M'}${xs.value[i]},${y(p.value)}`).join(' '))
const ticks = computed(() => [0, props.max / 2, props.max])

const hover = ref(-1)
function onMove(e: MouseEvent) {
  const svg = (e.currentTarget as SVGElement).ownerSVGElement ?? (e.currentTarget as SVGSVGElement)
  const r = svg.getBoundingClientRect()
  const x = ((e.clientX - r.left) / (r.width || 1)) * W.value
  const i = nearestIndex(xs.value, x)
  if (i < 0) return
  hover.value = i
  const p = props.points[i]
  show(e, [p.label, `${p.value}${props.unit ? ' ' + props.unit : ''}`, ...(p.detail ? [p.detail] : [])])
}
function onLeave() {
  hover.value = -1
  hide()
}
const last = computed(() => props.points[props.points.length - 1])
</script>

<template>
  <figure class="viz-root chart" :class="{ compact }">
    <figcaption>
      <span>{{ title }}</span>
      <span v-if="compact && last" class="last">{{ last.value }}</span>
      <span v-if="subtitle" class="sub">{{ subtitle }}</span>
    </figcaption>
    <p v-if="!points.length" class="empty">No data yet.</p>
    <svg v-else :viewBox="`0 0 ${W} ${H}`" width="100%" role="img" :aria-label="`${title}: ${points.length} points, latest ${last?.value}`">
      <g v-if="!compact">
        <g v-for="t in ticks" :key="t">
          <line :x1="PAD.left" :x2="W - PAD.right" :y1="y(t)" :y2="y(t)" class="grid" />
          <text :x="PAD.left - 6" :y="y(t) + 3" class="tick" text-anchor="end">{{ t }}</text>
        </g>
        <text :x="xs[0]" :y="H - 5" class="tick" text-anchor="start">{{ points[0].label }}</text>
        <text v-if="points.length > 1" :x="xs[xs.length - 1]" :y="H - 5" class="tick" text-anchor="end">{{ last?.label }}</text>
      </g>
      <line v-else :x1="PAD.left" :x2="W - PAD.right" :y1="y(0)" :y2="y(0)" class="grid" />
      <path :d="path" class="line" />
      <line v-if="hover >= 0" :x1="xs[hover]" :x2="xs[hover]" :y1="PAD.top" :y2="PAD.top + plotH" class="cross" />
      <circle
        v-for="(p, i) in points"
        :key="i"
        :cx="xs[i]"
        :cy="y(p.value)"
        :r="i === hover ? 5 : compact ? 0 : 4"
        class="dot"
        :class="{ on: i === hover }"
      />
      <!-- Hit target: the whole plot, so hovering anywhere snaps to the nearest point -->
      <rect
        :x="PAD.left - 4"
        :y="PAD.top"
        :width="plotW + 8"
        :height="plotH"
        fill="transparent"
        class="hit"
        @mousemove="onMove"
        @mouseenter="onMove"
        @mouseleave="onLeave"
      />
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
  display: flex;
  gap: 8px;
  align-items: baseline;
  font-size: 13px;
  color: var(--viz-text);
  margin-bottom: 4px;
}
.compact figcaption {
  font-size: 12px;
}
.last {
  margin-left: auto;
  font-variant-numeric: tabular-nums;
  font-weight: 600;
}
.sub {
  color: var(--viz-text-2);
  font-size: 11px;
}
.empty {
  color: var(--viz-text-2);
  font-size: 12px;
  margin: 8px 0;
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
.line {
  fill: none;
  stroke: var(--viz-bar);
  stroke-width: 2;
  stroke-linejoin: round;
  stroke-linecap: round;
}
.dot {
  fill: var(--viz-bar);
  stroke: var(--viz-surface);
  stroke-width: 2; /* surface ring so overlapping markers stay distinct */
}
.cross {
  stroke: var(--viz-text-2);
  stroke-width: 1;
  stroke-dasharray: 3 3;
}
.strong {
  font-weight: 600;
}
</style>
