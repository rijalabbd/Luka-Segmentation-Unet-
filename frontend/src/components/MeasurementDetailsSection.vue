<script setup lang="ts">
import { computed } from 'vue'
import type { VisitRecord } from '@/types/patient'
import { formatDateID, formatDecimalID, formatSignedDecimalID } from '@/utils/formatters'
import { sortVisitsChronologically } from '@/utils/trendChart'
import { buildActiveWarnings } from '@/utils/visitWarnings'

interface Props {
  visits: VisitRecord[]
}

const props = defineProps<Props>()

const sortedVisits = computed(() => sortVisitsChronologically(props.visits))
const baselineVisit = computed<VisitRecord | null>(() => sortedVisits.value[0] ?? null)

function visitNumber(v: VisitRecord, idx: number): number {
  return v.visit_index ?? idx + 1
}

function modeText(v: VisitRecord): string {
  return v.measure_mode === 'calibrated' ? 'Terkalibrasi cm²' : 'Relatif %'
}

function areaText(v: VisitRecord): string {
  if (v.measure_mode === 'calibrated' && v.area_cm2 !== null) {
    return `${formatDecimalID(v.area_cm2)} cm² (setara ${formatDecimalID(v.area_pct)}%)`
  }
  return `${formatDecimalID(v.area_pct)}%`
}

function baselineTextForVisit(v: VisitRecord): string {
  const base = baselineVisit.value
  if (!base) return '—'
  const useCal =
    v.pac_basis === 'calibrated' ||
    (v.visit_index === 1 && v.measure_mode === 'calibrated')
  if (useCal && base.area_cm2 !== null) {
    return `${formatDecimalID(base.area_cm2)} cm²`
  }
  return `${formatDecimalID(base.area_pct)}%`
}

function pacText(v: VisitRecord, idx: number): string {
  if (visitNumber(v, idx) === 1) return 'Titik Acuan (A₀)'
  if (v.pac === null || v.pac === undefined || Number.isNaN(v.pac)) {
    return 'Tidak dapat dihitung'
  }
  const basis = v.pac_basis === 'calibrated' ? 'Basis cm²' : 'Basis Relatif %'
  return `${formatSignedDecimalID(v.pac, 1)}% (${basis})`
}

function deltaText(v: VisitRecord, idx: number): string {
  if (visitNumber(v, idx) === 1) return '—'
  if (v.delta_area === null || v.delta_area === undefined) return '—'
  const unit = v.pac_basis === 'calibrated' ? 'cm²' : 'pp'
  return `${formatSignedDecimalID(v.delta_area, 2)} ${unit}`
}

function scaleText(v: VisitRecord): string {
  if (v.scale_cm_per_px === null || v.scale_cm_per_px === undefined) return '—'
  return `${formatDecimalID(v.scale_cm_per_px, 4)} cm/px`
}

function warningsText(v: VisitRecord): string {
  const list = buildActiveWarnings(v.warnings, v.pac_basis)
  if (list.length === 0) return '—'
  return list.map((w) => `${w.title}: ${w.text}`).join(' | ')
}
</script>

<template>
  <details v-if="sortedVisits.length > 0" id="detailPengukuran" class="card details-card">
    <summary class="details-summary">
      <span>Detail pengukuran</span>
      <svg
        class="chev"
        viewBox="0 0 16 16"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
        stroke-linecap="round"
        stroke-linejoin="round"
        aria-hidden="true"
      >
        <path d="M4 6l4 4 4-4" />
      </svg>
    </summary>

    <div class="details-body">
      <p class="formula">
        PAC = (A₀ − Aₜ) / A₀ × 100%. Positif = mengecil, negatif = membesar.
      </p>

      <div
        class="details-scroll"
        tabindex="0"
        role="region"
        aria-label="Tabel detail pengukuran per kunjungan, dapat digeser horizontal"
      >
        <table>
          <thead>
            <tr>
              <th scope="col">Kunjungan</th>
              <th scope="col">Tanggal</th>
              <th scope="col">Mode ukur</th>
              <th scope="col">Luas</th>
              <th scope="col">A₀</th>
              <th scope="col">PAC</th>
              <th scope="col">ΔA</th>
              <th scope="col">Skala s</th>
              <th scope="col">Peringatan</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(v, idx) in sortedVisits" :key="v.id">
              <td>
                Kunjungan {{ visitNumber(v, idx) }}
                <small v-if="visitNumber(v, idx) === 1" class="muted-sub">Baseline</small>
              </td>
              <td>{{ formatDateID(v.visit_date) }}</td>
              <td>{{ modeText(v) }}</td>
              <td class="mono">{{ areaText(v) }}</td>
              <td class="mono">{{ baselineTextForVisit(v) }}</td>
              <td class="mono">{{ pacText(v, idx) }}</td>
              <td class="mono">{{ deltaText(v, idx) }}</td>
              <td class="mono">{{ scaleText(v) }}</td>
              <td class="warn-col">{{ warningsText(v) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </details>
</template>

<style scoped>
.card {
  background: rgba(255, 255, 255, 0.78);
  -webkit-backdrop-filter: blur(14px) saturate(1.35);
  backdrop-filter: blur(14px) saturate(1.35);
  border: 1px solid rgba(255, 255, 255, 0.92);
  border-radius: 20px;
  box-shadow: 0 14px 34px -18px rgba(11, 46, 51, 0.12);
}
.details-card {
  margin-top: 16px;
}
.details-summary {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-height: 44px;
  padding: 12px 20px;
  font-size: 14px;
  font-weight: 600;
  color: var(--navy);
  cursor: pointer;
  list-style: none;
}
.details-summary::-webkit-details-marker {
  display: none;
}
.details-summary:hover {
  background: rgba(230, 246, 242, 0.5);
  border-radius: 20px;
}
.details-card[open] .details-summary {
  border-bottom: 1px solid var(--border);
  border-bottom-left-radius: 0;
  border-bottom-right-radius: 0;
}
.chev {
  width: 16px;
  height: 16px;
  flex: none;
  color: var(--text-2);
  transition: transform var(--dur, 180ms) ease;
}
.details-card[open] .chev {
  transform: rotate(180deg);
}
.details-body {
  padding: 14px 20px 18px;
}
.formula {
  margin: 0 0 12px;
  font-size: 13px;
  color: var(--text-2);
  font-family: var(--mono);
  overflow-wrap: anywhere;
}
.details-scroll {
  overflow-x: auto;
  max-width: 100%;
  border-top: 1px solid var(--border);
}
table {
  width: 100%;
  min-width: 820px;
  border-collapse: collapse;
}
th {
  font-size: 12px;
  font-weight: 600;
  text-align: left;
  color: var(--text-2);
  background: rgba(230, 246, 242, 0.55);
  padding: 9px 12px;
  border-bottom: 1px solid var(--border);
  white-space: nowrap;
}
td {
  font-size: 13px;
  color: var(--text);
  padding: 10px 12px;
  border-bottom: 1px solid var(--border);
  vertical-align: top;
}
tr:last-child td {
  border-bottom: 0;
}
.mono {
  font-family: var(--mono);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.muted-sub {
  display: block;
  font-size: 12px;
  color: var(--muted);
}
.warn-col {
  min-width: 200px;
  font-size: 12.5px;
  color: var(--text-2);
}
@media (max-width: 760px) {
  .details-summary {
    padding: 12px 16px;
  }
  .details-body {
    padding: 12px 14px 16px;
  }
}
@media (prefers-reduced-motion: reduce) {
  .chev {
    transition: none;
  }
}
</style>
