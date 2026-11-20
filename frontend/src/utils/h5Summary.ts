import {
  getVisitTrendBadge,
  resolveTrendStatusKey,
  type TrendBadgeInfo,
} from '../lib/trenLabels.ts'
import type { PatientSummary, VisitRecord } from '../types/patient.ts'
import { sortVisitsChronologically } from './trendChart.ts'
import {
  buildActiveWarnings,
  formatComparisonArea,
  getTrendCssClass,
  type TrendClass,
  type WarningMeta,
} from './visitWarnings.ts'

export const CHANGE_DEPENDENT_WARNING_CODES = new Set([
  'DISTANCE_SENSITIVE',
  'DISTANCE_LARGE',
  'MIXED_BASIS',
  'LOW_BASELINE',
])

export function isChangeDependentWarning(code: string): boolean {
  return CHANGE_DEPENDENT_WARNING_CODES.has(code)
}

export function filterH5DisplayWarnings(
  warnings: string[] | null | undefined,
  pacBasis: 'relative' | 'calibrated' | null | undefined,
  pac: number | null | undefined,
): WarningMeta[] {
  const active = buildActiveWarnings(warnings, pacBasis)
  if (pac === null || pac === undefined || Number.isNaN(pac)) {
    return active.filter((w) => !CHANGE_DEPENDENT_WARNING_CODES.has(w.code))
  }
  return active
}

export function formatVisitDisplayArea(v: VisitRecord): string {
  if (v.measure_mode === 'calibrated' && v.area_cm2 !== null) {
    return formatComparisonArea(v.area_cm2, ' cm²')
  }
  return formatComparisonArea(v.area_pct, '%')
}

export interface H5BarsParams {
  awal: number
  sekarang: number
  unit: '%' | ' cm²'
}

export interface H5Verdict {
  kind: 'empty' | 'first_visit' | 'pac_null' | 'compared'
  showBadge: boolean
  badge: TrendBadgeInfo | null
  sentence: string
  showBars: boolean
  barsParams: H5BarsParams | null
  trendClass: TrendClass
}

/**
 * Susun vonis ringkas H5 memakai `latest.pac` (field yang sama dengan kartu PAC sebelumnya).
 */
export function buildH5Verdict(
  visits: VisitRecord[],
  patient?: PatientSummary | null,
): H5Verdict {
  const sorted = sortVisitsChronologically(visits)
  if (sorted.length === 0) {
    return {
      kind: 'empty',
      showBadge: false,
      badge: null,
      sentence: 'Belum ada kunjungan.',
      showBars: false,
      barsParams: null,
      trendClass: 'na',
    }
  }

  if (sorted.length === 1) {
    return {
      kind: 'first_visit',
      showBadge: true,
      badge: getVisitTrendBadge(null, 1),
      sentence: 'Perbandingan tersedia mulai kunjungan kedua.',
      showBars: false,
      barsParams: null,
      trendClass: 'na',
    }
  }

  const baseline = sorted[0]!
  const latest = sorted[sorted.length - 1]!
  const latestNum = latest.visit_index ?? sorted.length
  const pacVal = latest.pac

  if (pacVal === null || pacVal === undefined || Number.isNaN(pacVal)) {
    const baseZeroPct = baseline.area_pct <= 0 || baseline.n_wound_px <= 0
    const sentence = baseZeroPct
      ? 'Belum bisa dibandingkan: luas luka kunjungan pertama terbaca 0%. Periksa foto pertama.'
      : 'Belum bisa dibandingkan: hasil perbandingan belum tersimpan pada kunjungan terakhir.'
    return {
      kind: 'pac_null',
      showBadge: true,
      badge: getVisitTrendBadge('tidak_dapat_dihitung', latestNum),
      sentence,
      showBars: false,
      barsParams: null,
      trendClass: 'na',
    }
  }

  const roundedPct = Math.round(Math.abs(pacVal))
  const rawTrend = latest.trend_status || patient?.trend_status
  const key = resolveTrendStatusKey(rawTrend, { emptyAsBelumAda: false })

  let sentence = 'Belum bisa dibandingkan: status perbandingan belum tersedia.'
  if (key === 'menurun') {
    sentence = `Luka mengecil ${roundedPct}% sejak kunjungan pertama`
  } else if (key === 'meningkat') {
    sentence = `Luka membesar ${roundedPct}% sejak kunjungan pertama`
  } else if (key === 'stabil') {
    sentence = 'Luas luka relatif sama dengan kunjungan pertama'
  }

  const useCalibratedBars =
    latest.pac_basis === 'calibrated' &&
    baseline.area_cm2 !== null &&
    latest.area_cm2 !== null
  const barsParams: H5BarsParams = useCalibratedBars
    ? { awal: baseline.area_cm2!, sekarang: latest.area_cm2!, unit: ' cm²' }
    : { awal: baseline.area_pct, sekarang: latest.area_pct, unit: '%' }

  return {
    kind: 'compared',
    showBadge: true,
    badge: getVisitTrendBadge(key, latestNum),
    sentence,
    showBars: true,
    barsParams,
    trendClass: getTrendCssClass(rawTrend),
  }
}

export function formatVisitChangePhrase(v: VisitRecord, visitNumber: number): string {
  if (visitNumber === 1) return '—'
  if (v.pac === null || v.pac === undefined || Number.isNaN(v.pac)) return '—'

  const roundedPct = Math.round(Math.abs(v.pac))
  const key = resolveTrendStatusKey(v.trend_status, { emptyAsBelumAda: false })
  if (key === 'menurun') return `Mengecil ${roundedPct}%`
  if (key === 'meningkat') return `Membesar ${roundedPct}%`
  if (key === 'stabil') return 'Relatif sama'
  return '—'
}

export function getVisitsNewestFirst(visits: VisitRecord[]): VisitRecord[] {
  return [...sortVisitsChronologically(visits)].reverse()
}

export function getLatestVisitForDeletion(visits: VisitRecord[]): VisitRecord | null {
  const sorted = sortVisitsChronologically(visits)
  return sorted.length > 0 ? sorted[sorted.length - 1] ?? null : null
}
