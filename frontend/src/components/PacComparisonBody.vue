<script setup lang="ts">
import { computed } from 'vue'
import AreaComparisonBars from '@/components/AreaComparisonBars.vue'
import { formatSignedDecimalID } from '@/utils/formatters'
import {
  buildActiveWarnings,
  formatTrendSummary,
} from '@/utils/visitWarnings'

interface Props {
  pacBasis: 'relative' | 'calibrated' | null
  pac: number | null
  deltaArea: number | null
  trendStatus: string | null
  warnings: string[] | null | undefined
  awalArea: number | null
  sekarangArea: number | null
  isZeroFollowUpArea?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  isZeroFollowUpArea: false,
})

const isCalibratedBasis = computed(() => props.pacBasis === 'calibrated')

const trendSummary = computed(() => formatTrendSummary(props.trendStatus, props.pac))

const pacTooltipText = computed(() => {
  if (props.pac === null || props.pac === undefined || Number.isNaN(props.pac)) {
    return 'Selisih luas awal dan luas sekarang, dibagi luas awal.'
  }
  const signed = `${formatSignedDecimalID(props.pac, 1)}%`
  const meaning =
    props.pac < 0
      ? 'Negatif = luka membesar.'
      : props.pac > 0
        ? 'Positif = luka mengecil.'
        : 'Nol = luas tidak berubah.'
  return `Perubahan luas (PAC): ${signed}. ${meaning}`
})

const activeWarnings = computed(() => buildActiveWarnings(props.warnings, props.pacBasis))

const distanceWarnings = computed(() =>
  activeWarnings.value.filter(
    (w) => w.code === 'DISTANCE_SENSITIVE' || w.code === 'DISTANCE_LARGE',
  ),
)

const otherWarnings = computed(() =>
  activeWarnings.value.filter(
    (w) => w.code !== 'DISTANCE_SENSITIVE' && w.code !== 'DISTANCE_LARGE',
  ),
)
</script>

<template>
  <section id="pacCard" class="panel metric" aria-labelledby="m2">
    <div class="m-head">
      <div class="m-title-group">
        <div id="m2" class="m-label">Perubahan luas</div>
        <details class="info-pop">
          <summary aria-label="Info perhitungan perubahan luas">?</summary>
          <div id="pacTooltipBody" class="info-pop-body" role="note">
            {{ pacTooltipText }}
          </div>
        </details>
      </div>
      <span id="modeBadge" class="modebadge" :class="isCalibratedBasis ? 'cal' : 'rel'">
        {{ isCalibratedBasis ? 'Terkalibrasi cm²' : 'Dari foto' }}
      </span>
    </div>

    <div id="pacTrendBadge" class="status-hero" :class="trendSummary.cssClass">
      <div class="status-main">
        <span class="status-arrow" aria-hidden="true">{{ trendSummary.arrow }}</span>
        <span id="pacTrendHeadline">{{ trendSummary.headline }}</span>
      </div>
      <p class="status-neutral">Hasil dari foto. Dokter akan menilai langsung.</p>
    </div>

    <div
      v-for="w in distanceWarnings"
      :key="w.code"
      class="warn"
      :class="{ strong: w.strong }"
      :data-code="w.code"
      :role="w.role"
    >
      <div>
        <b>{{ w.title }}</b>
        <span>{{ w.text }}</span>
      </div>
    </div>

    <AreaComparisonBars
      :awal="awalArea"
      :sekarang="sekarangArea"
      :unit="isCalibratedBasis ? ' cm²' : '%'"
      :trend-class="trendSummary.cssClass"
    />

    <div v-if="pac === null" id="a0ZeroNotice" class="info-box warn" role="status">
      <div>
        <b>Perubahan luas belum dapat dihitung</b>
        <span>
          Luas pemeriksaan pertama bernilai 0,0%, sehingga persentase perubahan tidak dapat dihitung.
        </span>
      </div>
    </div>

    <div v-if="isZeroFollowUpArea" id="zeroAreaNotice" class="info-box neutral" role="status">
      <div>
        <b>Luas luka tercatat 0,0%</b>
        <span>Luas luka pada foto tercatat 0 piksel (0,0%).</span>
      </div>
    </div>

    <div
      v-for="w in otherWarnings"
      :key="w.code"
      class="warn"
      :class="{ strong: w.strong }"
      :data-code="w.code"
      :role="w.role"
    >
      <div>
        <b>{{ w.title }}</b>
        <span>{{ w.text }}</span>
      </div>
    </div>
  </section>
</template>

<style scoped>
.panel {
  background: #ffffff;
  -webkit-backdrop-filter: blur(16px) saturate(1.4);
  backdrop-filter: blur(16px) saturate(1.4);
  border: 1px solid var(--border);
  border-radius: 22px;
  box-shadow:
    0 6px 18px -12px rgba(35, 33, 30, 0.1);
}
.metric {
  padding: 18px 20px;
}
.m-head {
  position: relative;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.m-title-group {
  display: flex;
  align-items: center;
  gap: 8px;
}
.m-label {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-2);
}
.modebadge {
  font-size: 12.5px;
  font-weight: 600;
  padding: 4px 11px;
  border-radius: 999px;
  border: 0;
  white-space: nowrap;
}
.modebadge.cal {
  color: var(--green);
  background: var(--green-bg);
}
.modebadge.rel {
  color: var(--teal);
  background: #ebf2ee;
}
.info-pop {
  position: relative;
  display: inline-block;
}
.info-pop summary {
  list-style: none;
  width: 26px;
  height: 26px;
  border-radius: 999px;
  border: 0;
  background: #ebf2ee;
  color: var(--teal);
  font-size: 13px;
  font-weight: 700;
  display: grid;
  place-items: center;
  cursor: pointer;
  user-select: none;
}
.info-pop summary::-webkit-details-marker {
  display: none;
}
.info-pop summary:hover {
  background: var(--teal);
  color: #ffffff;
}
.info-pop-body {
  position: absolute;
  left: 0;
  top: calc(100% + 6px);
  width: min(260px, 75vw);
  z-index: 15;
  padding: 10px 12px;
  background: #fdfbf7;
  border: 1px solid var(--border-strong);
  border-radius: 12px;
  box-shadow: 0 10px 26px rgba(35, 33, 30, 0.12);
  font-size: 14px;
  line-height: 1.5;
  color: var(--text-2);
}
@media (max-width: 640px) {
  .info-pop {
    position: static;
  }
  .info-pop-body {
    left: 0;
    right: 0;
    width: auto;
    max-width: 100%;
    top: calc(100% + 4px);
  }
}
.status-hero {
  margin-top: 12px;
  padding: 12px 0 4px;
  border: 0;
  border-top: 1px solid #e5ddd0;
  border-radius: 0;
  background: transparent;
}
.status-main {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 14px;
  border-radius: 999px;
  border: 0;
  background: var(--green-bg);
  color: var(--green);
  font-size: 16px;
  font-weight: 700;
  line-height: 1.25;
}
.status-hero.flat .status-main {
  color: var(--amber);
  background: var(--amber-bg);
}
.status-hero.up .status-main {
  color: var(--error);
  background: var(--error-bg);
}
.status-hero.na .status-main {
  color: var(--text-2);
  background: #f4efe7;
}
.status-arrow {
  font-size: 19px;
  line-height: 1;
}
.status-neutral {
  margin: 8px 0 0;
  font-size: 14px;
  font-weight: 500;
  color: var(--text-2);
  line-height: 1.45;
}
.warn,
.info-box {
  margin-top: 12px;
  padding: 10px 0 0;
  font-size: 14px;
  line-height: 1.5;
  color: var(--amber);
  background: transparent;
  border: 0;
  border-top: 1px solid #dfc092;
  border-radius: 0;
}
.info-box.neutral {
  color: var(--navy);
  background: transparent;
  border-top-color: rgba(46, 94, 84, 0.3);
}
.warn.strong {
  border-top-width: 2px;
  border-top-color: var(--amber);
}
.warn b,
.info-box b {
  display: block;
  font-weight: 700;
  margin-bottom: 2px;
}
</style>
