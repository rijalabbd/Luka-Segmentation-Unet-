<script setup lang="ts">
import { computed } from 'vue'
import { buildAreaComparisonBars, type TrendClass } from '@/utils/visitWarnings'

interface Props {
  awal: number | null | undefined
  sekarang: number | null | undefined
  unit: '%' | ' cm²'
  trendClass: TrendClass
}

const props = defineProps<Props>()

const bars = computed(() =>
  buildAreaComparisonBars({
    awal: props.awal,
    sekarang: props.sekarang,
    unit: props.unit,
  }),
)
</script>

<template>
  <div v-if="bars.length" class="bars" role="group" aria-label="Perbandingan luas awal dan sekarang">
    <div v-for="bar in bars" :key="bar.key" class="bar-row" :data-bar="bar.key">
      <span class="bar-label">{{ bar.label }}</span>
      <div class="bar-track" aria-hidden="true">
        <div
          class="bar-fill"
          :class="[bar.key, bar.key === 'sekarang' ? trendClass : '']"
          :style="{ width: `${bar.widthPct}%` }"
        ></div>
      </div>
      <span class="bar-val">{{ bar.valueText }}</span>
    </div>
  </div>
</template>

<style scoped>
.bars {
  margin-top: 14px;
  display: grid;
  gap: 10px;
}
.bar-row {
  display: grid;
  grid-template-columns: 74px minmax(0, 1fr) auto;
  align-items: center;
  gap: 10px;
  min-width: 0;
}
.bar-label {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-2);
}
.bar-track {
  height: 12px;
  background: #ece5da;
  border-radius: 999px;
  overflow: hidden;
  min-width: 0;
}
.bar-fill {
  height: 100%;
  border-radius: 999px;
}
.bar-fill.awal {
  background: #6e685f;
}
.bar-fill.sekarang.down {
  background: var(--green);
}
.bar-fill.sekarang.flat {
  background: var(--amber);
}
.bar-fill.sekarang.up {
  background: var(--error);
}
.bar-fill.sekarang.na {
  background: var(--navy);
}
.bar-val {
  font-family: var(--mono);
  font-variant-numeric: tabular-nums;
  font-size: 14px;
  font-weight: 700;
  color: var(--navy);
  min-width: 66px;
  text-align: right;
}
</style>
