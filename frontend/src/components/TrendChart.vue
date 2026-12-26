<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import type { VisitRecord } from '@/types/patient'
import { formatDateID } from '@/utils/formatters'
import { computeTrendChartModel, formatPlainChange, type ChartPoint, type ChartSeries } from '@/utils/trendChart'

interface Props {
  visits: VisitRecord[]
  patientId: string
}

const props = defineProps<Props>()

const wrapRef = ref<HTMLDivElement | null>(null)
const containerWidth = ref(720)
const hoveredTip = ref<{
  x: number
  y: number
  title: string
  detail: string
  area: string
} | null>(null)

let resizeObserver: ResizeObserver | null = null

function updateWidth() {
  if (!wrapRef.value) return
  const w = Math.floor(wrapRef.value.clientWidth - 14)
  if (w > 220) containerWidth.value = w
}

onMounted(() => {
  updateWidth()
  if (typeof ResizeObserver !== 'undefined' && wrapRef.value) {
    resizeObserver = new ResizeObserver(() => updateWidth())
    resizeObserver.observe(wrapRef.value)
  } else {
    window.addEventListener('resize', updateWidth)
  }
})

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  window.removeEventListener('resize', updateWidth)
})

const isCompact = computed(() => containerWidth.value < 500)
const model = computed(() =>
  computeTrendChartModel(props.visits, containerWidth.value, isCompact.value),
)

const tooltipStyle = computed(() => {
  if (!hoveredTip.value) return {}
  const left = Math.min(Math.max(8, hoveredTip.value.x - 80), Math.max(8, model.value.width - 210))
  const top = Math.max(8, hoveredTip.value.y - 68)
  return { left: `${left}px`, top: `${top}px` }
})

function formatPointLabel(p: ChartPoint): string {
  if (p.visitNumber === 1) return 'Awal'
  const rounded = Math.round(p.pac)
  if (rounded === 0) return '0%'
  return `${rounded > 0 ? '+' : '−'}${Math.abs(rounded)}%`
}

function pointFill(series: ChartSeries, p: ChartPoint): string {
  if (series.id === 'relative' && model.value.mode === 'mixed_dual') return '#ffffff'
  if (
    series.id === 'relative' &&
    model.value.hasMixedMeasurementModes &&
    p.measureMode === 'calibrated'
  ) {
    return '#ebf2ee'
  }
  return '#ffffff'
}

function pointStroke(series: ChartSeries, p: ChartPoint): string {
  if (series.id === 'calibrated') return '#2e5e54'
  if (p.measureMode === 'calibrated') return '#2e5e54'
  return '#23211e'
}

function showTip(_series: ChartSeries, p: ChartPoint) {
  hoveredTip.value = {
    x: p.x,
    y: p.y,
    title: `Kunjungan ${p.visitNumber} · ${formatDateID(p.visitDate)}`,
    detail: formatPlainChange(p.pac, p.visitNumber, p.trendStatus),
    area: `Luas: ${p.areaText}`,
  }
}

function hideTip() {
  hoveredTip.value = null
}
</script>

<template>
  <section v-if="model.canPlot" class="card section" aria-labelledby="t-chart">
    <div class="sec-head">
      <h2 id="t-chart">Perkembangan luas luka</h2>
    </div>

    <div ref="wrapRef" class="chart-wrap">
      <div class="svg-host">
        <svg
          xmlns="http://www.w3.org/2000/svg"
          :width="model.width"
          :height="model.height"
          :viewBox="`0 0 ${model.width} ${model.height}`"
          role="img"
          :aria-label="model.ariaLabel"
          aria-labelledby="ch-t ch-d"
          focusable="false"
        >
          <title id="ch-t">Grafik perkembangan luas luka pasien {{ patientId }}</title>
          <desc id="ch-d">{{ model.description }}</desc>

          <text class="y-dir up" x="4" y="14">↑ Mengecil</text>

          <g v-for="t in model.ticks" :key="t.value">
            <line
              :x1="model.plotLeft"
              :x2="model.plotRight"
              :y1="t.y"
              :y2="t.y"
              :stroke="t.isZero ? '#b8afa0' : '#e5ddd0'"
              :stroke-width="t.isZero ? 1.5 : 1"
            />
            <text class="tk" :x="model.plotLeft - 8" :y="t.y + 4" text-anchor="end">
              {{ t.label }}
            </text>
          </g>

          <text class="y-dir down" x="4" :y="model.plotBottom + 23">↓ Membesar</text>

          <g v-for="s in model.series" :key="s.id">
            <polyline
              v-if="s.points.length >= 2"
              class="trend-polyline"
              fill="none"
              :stroke="s.stroke"
              stroke-width="3"
              stroke-linejoin="round"
              stroke-linecap="round"
              pathLength="100"
              :stroke-dasharray="s.dashed ? '6 5' : undefined"
              :points="s.polylinePoints"
            />

            <g
              v-for="p in s.points"
              :key="`${s.id}-${p.visitId}`"
              class="pt"
              tabindex="0"
              :aria-label="
                p.visitNumber === 1
                  ? `Kunjungan 1, titik awal, ${formatDateID(p.visitDate)}, luas ${p.areaText}`
                  : `Kunjungan ${p.visitNumber}, ${formatDateID(p.visitDate)}: ${formatPlainChange(p.pac, p.visitNumber, p.trendStatus)}, luas ${p.areaText}`
              "
              @mouseenter="showTip(s, p)"
              @mouseleave="hideTip"
              @focus="showTip(s, p)"
              @blur="hideTip"
            >
              <circle
                class="pt-dot"
                :cx="p.x"
                :cy="p.y"
                r="6"
                :fill="pointFill(s, p)"
                :stroke="pointStroke(s, p)"
                stroke-width="3"
              />
              <circle class="pt-ring" :cx="p.x" :cy="p.y" r="10" fill="none" />
              <circle :cx="p.x" :cy="p.y" r="24" fill="transparent" />
              <text
                v-if="p.visitNumber !== 1"
                class="vl"
                :x="p.x"
                :y="p.y - 12 - (s.id === 'relative' && model.mode === 'mixed_dual' ? 14 : p.staggerTop * 16)"
                text-anchor="middle"
              >
                {{ formatPointLabel(p) }}
              </text>
            </g>
          </g>

          <g v-for="xv in model.xAxisVisits" :key="`x-${xv.visitId}`">
            <text
              class="xl"
              :x="xv.x"
              :y="model.xAxisLabelY + xv.staggerX * 28"
              text-anchor="middle"
            >
              K{{ xv.visitNumber }}
            </text>
            <text
              class="xd"
              :x="xv.x"
              :y="model.xAxisLabelY + 15 + xv.staggerX * 28"
              text-anchor="middle"
            >
              {{ xv.shortDate }}
            </text>
          </g>
        </svg>

        <div v-if="hoveredTip" class="chart-tip" role="tooltip" :style="tooltipStyle">
          <b>{{ hoveredTip.title }}</b>
          <div>{{ hoveredTip.detail }}</div>
          <div>{{ hoveredTip.area }}</div>
        </div>
      </div>
    </div>

    <div class="chart-notes">
      <p class="chart-note">Jarak antar titik mengikuti selisih hari.</p>
      <p v-if="model.hasMixedMeasurementModes" class="chart-note">
        Sebagian foto memakai penggaris; grafik memakai skala foto agar bisa dibandingkan.
      </p>
    </div>
  </section>
</template>

<style scoped>
.card {
  background: #ffffff;
  -webkit-backdrop-filter: blur(16px) saturate(1.4);
  backdrop-filter: blur(16px) saturate(1.4);
  border: 1px solid var(--border);
  border-radius: 22px;
  box-shadow:
    0 6px 18px -12px rgba(35, 33, 30, 0.1);
}
.section {
  margin-top: 16px;
}
.sec-head {
  padding: 18px 22px 0;
}
.sec-head h2 {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  color: var(--navy);
}
.chart-wrap {
  padding: 8px 10px 6px;
  position: relative;
  overflow: hidden;
  min-width: 0;
}
.svg-host {
  position: relative;
  min-width: 0;
}
.chart-wrap svg {
  display: block;
  max-width: 100%;
  height: auto;
}
.trend-polyline:not([stroke-dasharray]) {
  stroke-dasharray: 100;
  animation: h5-chart-draw 920ms cubic-bezier(0.22, 1, 0.36, 1) backwards;
}
@keyframes h5-chart-draw {
  from {
    stroke-dashoffset: 100;
  }
  to {
    stroke-dashoffset: 0;
  }
}
.chart-wrap text {
  font-family: var(--sans);
  font-size: 12px;
  fill: var(--muted);
}
.chart-wrap .y-dir {
  font-size: 12px;
  font-weight: 700;
}
.chart-wrap .y-dir.up {
  fill: var(--teal);
}
.chart-wrap .y-dir.down {
  fill: var(--amber);
}
.chart-wrap .tk {
  font-family: var(--mono);
  font-size: 12px;
}
.chart-wrap .xl {
  fill: var(--text);
  font-weight: 600;
}
.chart-wrap .xd {
  font-family: var(--mono);
  font-size: 12px;
}
.chart-wrap .vl {
  font-family: var(--mono);
  font-weight: 700;
  fill: var(--navy);
  paint-order: stroke;
  stroke: #fff;
  stroke-width: 4px;
  stroke-linejoin: round;
}
.pt {
  cursor: pointer;
  outline: none;
}
.pt-ring {
  stroke: transparent;
  stroke-width: 2.5px;
}
.pt:focus-visible .pt-ring {
  stroke: var(--navy);
}
.chart-tip {
  position: absolute;
  z-index: 10;
  pointer-events: none;
  background: var(--navy);
  color: #fff;
  font-size: 12px;
  line-height: 1.45;
  padding: 8px 10px;
  border-radius: 6px;
  box-shadow: 0 6px 18px rgba(35, 33, 30, 0.2);
  white-space: nowrap;
}
.chart-notes {
  padding: 0 20px 14px;
  display: grid;
  gap: 2px;
}
.chart-note {
  margin: 0;
  font-size: 12px;
  color: var(--muted);
}
@media (max-width: 760px) {
  .card {
    border-radius: 18px;
  }
  .sec-head {
    padding: 14px 16px 0;
  }
  .chart-notes {
    padding: 0 16px 12px;
  }
}
@media (prefers-reduced-motion: reduce) {
  .trend-polyline:not([stroke-dasharray]) {
    animation: none;
  }
}
</style>
