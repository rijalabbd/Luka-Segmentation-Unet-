/**
 * Kamus istilah bahasa awam tunggal yang dipakai bersama oleh H2, H4, dan H5.
 */
export const TREN_LABELS = {
  meningkat: 'Terlihat membesar',
  menurun: 'Terlihat mengecil',
  stabil: 'Relatif sama',
  tidak_dapat_dihitung: 'Belum ada pembanding',
  baseline: 'Kunjungan pertama',
  belum_ada: 'Belum ada kunjungan',
} as const

export type TrenStatusKey = keyof typeof TREN_LABELS

export type TrendBadgeTone = 'good' | 'warn' | 'neutral' | 'new'

export interface TrendBadgeInfo {
  key: TrenStatusKey
  label: string
  tone: TrendBadgeTone
}

/**
 * Petakan nilai mentah trend_status (backend maupun label frontend) ke kunci kamus TREN_LABELS.
 * Nilai tak dikenal aman jatuh ke `tidak_dapat_dihitung` ("Belum ada pembanding").
 */
export function resolveTrendStatusKey(
  status: string | null | undefined,
  options?: { isFirstVisit?: boolean; emptyAsBelumAda?: boolean },
): TrenStatusKey {
  if (options?.isFirstVisit) return 'baseline'

  const txt = (status || '').trim().toLowerCase()
  if (!txt || txt === 'belum_ada' || txt.includes('belum ada kunjungan')) {
    return options?.emptyAsBelumAda ? 'belum_ada' : 'tidak_dapat_dihitung'
  }
  if (
    txt === 'baseline' ||
    txt.includes('baseline') ||
    txt.includes('kunjungan awal') ||
    txt.includes('kunjungan pertama')
  ) {
    return 'baseline'
  }
  if (
    txt === 'tidak_dapat_dihitung' ||
    txt.includes('tidak dapat dihitung') ||
    txt.includes('belum ada pembanding')
  ) {
    return 'tidak_dapat_dihitung'
  }
  if (txt === 'menurun' || txt.includes('menurun') || txt.includes('mengecil')) {
    return 'menurun'
  }
  if (txt === 'meningkat' || txt.includes('meningkat') || txt.includes('membesar')) {
    return 'meningkat'
  }
  if (txt === 'stabil' || txt.includes('stabil') || txt.includes('relatif sama')) {
    return 'stabil'
  }
  return 'tidak_dapat_dihitung'
}

export function getTrendBadgeTone(key: TrenStatusKey): TrendBadgeTone {
  if (key === 'menurun') return 'good'
  if (key === 'meningkat') return 'warn'
  if (key === 'stabil') return 'neutral'
  return 'new'
}

export function formatPatientTrendBadge(status: string | null | undefined): string {
  const key = resolveTrendStatusKey(status, { emptyAsBelumAda: true })
  return TREN_LABELS[key]
}

export function getPatientTrendBadge(status: string | null | undefined): TrendBadgeInfo {
  const key = resolveTrendStatusKey(status, { emptyAsBelumAda: true })
  return { key, label: TREN_LABELS[key], tone: getTrendBadgeTone(key) }
}

export function formatVisitTrendBadge(
  status: string | null | undefined,
  visitNumber?: number | null,
): string {
  const key = resolveTrendStatusKey(status, {
    isFirstVisit: visitNumber === 1,
    emptyAsBelumAda: false,
  })
  return TREN_LABELS[key]
}

export function getVisitTrendBadge(
  status: string | null | undefined,
  visitNumber?: number | null,
): TrendBadgeInfo {
  const key = resolveTrendStatusKey(status, {
    isFirstVisit: visitNumber === 1,
    emptyAsBelumAda: false,
  })
  return { key, label: TREN_LABELS[key], tone: getTrendBadgeTone(key) }
}
