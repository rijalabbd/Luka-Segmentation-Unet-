/**
 * Kamus istilah bahasa awam tunggal yang dipakai bersama oleh H2 dan H4.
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

export function formatPatientTrendBadge(status: string | null | undefined): string {
  const txt = (status || '').trim().toLowerCase()
  if (!txt || txt === 'belum_ada') return TREN_LABELS.belum_ada
  if (txt === 'baseline' || txt.includes('baseline') || txt.includes('kunjungan awal')) {
    return TREN_LABELS.baseline
  }
  if (txt === 'tidak_dapat_dihitung' || txt.includes('tidak dapat dihitung')) {
    return TREN_LABELS.tidak_dapat_dihitung
  }
  if (txt === 'menurun' || txt.includes('menurun') || txt.includes('mengecil')) {
    return TREN_LABELS.menurun
  }
  if (txt === 'meningkat' || txt.includes('meningkat') || txt.includes('membesar')) {
    return TREN_LABELS.meningkat
  }
  if (txt === 'stabil' || txt.includes('stabil') || txt.includes('relatif sama')) {
    return TREN_LABELS.stabil
  }
  return TREN_LABELS.belum_ada
}
