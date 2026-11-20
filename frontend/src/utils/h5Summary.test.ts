import assert from 'node:assert/strict'
import test from 'node:test'
import {
  TREN_LABELS,
  formatPatientTrendBadge,
  formatVisitTrendBadge,
  getPatientTrendBadge,
  getVisitTrendBadge,
} from '../lib/trenLabels.ts'
import type { VisitRecord } from '../types/patient.ts'
import {
  buildH5Verdict,
  filterH5DisplayWarnings,
  formatVisitChangePhrase,
  formatVisitDisplayArea,
  getLatestVisitForDeletion,
  getVisitsNewestFirst,
  isChangeDependentWarning,
} from './h5Summary.ts'
import { buildAreaComparisonBars } from './visitWarnings.ts'

function makeVisit(overrides: Partial<VisitRecord> & { id: number; visit_date: string }): VisitRecord {
  return {
    patient_id: 'RM-TEST',
    status: 'final',
    visit_index: 1,
    image_path: null,
    mask_path: null,
    overlay_path: null,
    distance_confirmed: true,
    confirm_zero_area: false,
    n_wound_px: 3000,
    area_pct: 5.0,
    delta_area: null,
    pac: null,
    trend_status: null,
    measure_mode: 'relative',
    img_width_px: 1200,
    img_height_px: 900,
    calib_x1: null,
    calib_y1: null,
    calib_x2: null,
    calib_y2: null,
    calib_length_cm: null,
    scale_cm_per_px: null,
    area_cm2: null,
    pac_rel: null,
    pac_cm2: null,
    pac_basis: null,
    warnings: null,
    preview: null,
    clinician_notes: null,
    patient_narrative: null,
    narrative_source: null,
    created_at: '2026-10-01T00:00:00Z',
    confirmed_at: '2026-10-01T00:00:00Z',
    ...overrides,
  }
}

test('kamus pasien & per-kunjungan memetakan seluruh nilai trend_status termasuk nilai tak dikenal', () => {
  const backendCases: Array<[string | null | undefined, string, string]> = [
    ['Tren Menurun (Area Luka Mengecil)', TREN_LABELS.menurun, 'good'],
    ['Tren Meningkat (Area Luka Membesar)', TREN_LABELS.meningkat, 'warn'],
    ['Tren Stabil (Perubahan Minimal)', TREN_LABELS.stabil, 'neutral'],
    ['PAC tidak dapat dihitung', TREN_LABELS.tidak_dapat_dihitung, 'new'],
    ['Kunjungan awal (baseline)', TREN_LABELS.baseline, 'new'],
    ['status_tak_dikenal_v99', TREN_LABELS.tidak_dapat_dihitung, 'new'],
  ]

  for (const [raw, expectedLabel, expectedTone] of backendCases) {
    assert.equal(formatVisitTrendBadge(raw, 2), expectedLabel)
    assert.equal(getVisitTrendBadge(raw, 2).tone, expectedTone)
  }

  // Kunjungan pertama selalu dipaksa ke Kunjungan pertama
  assert.equal(formatVisitTrendBadge(null, 1), TREN_LABELS.baseline)
  assert.equal(getVisitTrendBadge('Tren Meningkat (Area Luka Membesar)', 1).label, TREN_LABELS.baseline)

  // Status pasien pada 0 kunjungan & nilai tak dikenal
  assert.equal(formatPatientTrendBadge('Belum ada kunjungan'), TREN_LABELS.belum_ada)
  assert.equal(getPatientTrendBadge(null).label, TREN_LABELS.belum_ada)
  assert.equal(formatPatientTrendBadge('xyz_unknown'), TREN_LABELS.tidak_dapat_dihitung)
})

test('buildH5Verdict menghasilkan kalimat awam, pembulatan PAC, dan kondisi PAC null yang tepat', () => {
  // 0 kunjungan
  const empty = buildH5Verdict([])
  assert.equal(empty.showBadge, false)
  assert.equal(empty.sentence, 'Belum ada kunjungan.')
  assert.equal(empty.showBars, false)

  // 1 kunjungan
  const v1Only = buildH5Verdict([makeVisit({ id: 1, visit_index: 1, visit_date: '2026-10-01', area_pct: 8.5 })])
  assert.equal(v1Only.showBadge, true)
  assert.equal(v1Only.badge?.label, 'Kunjungan pertama')
  assert.equal(v1Only.sentence, 'Perbandingan tersedia mulai kunjungan kedua.')
  assert.equal(v1Only.showBars, false)

  // Mengecil 21,1% -> 21%
  const down = buildH5Verdict([
    makeVisit({ id: 1, visit_index: 1, visit_date: '2026-10-03', area_pct: 10.26 }),
    makeVisit({
      id: 2,
      visit_index: 2,
      visit_date: '2026-10-24',
      area_pct: 8.1,
      pac: 21.1,
      pac_basis: 'relative',
      trend_status: 'Tren Menurun (Area Luka Mengecil)',
    }),
  ])
  assert.equal(down.badge?.label, 'Terlihat mengecil')
  assert.equal(down.badge?.tone, 'good')
  assert.equal(down.sentence, 'Luka mengecil 21% sejak kunjungan pertama')
  assert.equal(down.showBars, true)
  assert.equal(down.barsParams?.unit, '%')

  // Membesar -109,3% -> 109% dengan lencana .warn (bukan danger/red)
  const up = buildH5Verdict([
    makeVisit({ id: 1, visit_index: 1, visit_date: '2026-10-03', area_pct: 12.6 }),
    makeVisit({
      id: 2,
      visit_index: 2,
      visit_date: '2026-10-17',
      area_pct: 26.37,
      pac: -109.3,
      pac_basis: 'relative',
      trend_status: 'Tren Meningkat (Area Luka Membesar)',
    }),
  ])
  assert.equal(up.badge?.label, 'Terlihat membesar')
  assert.equal(up.badge?.tone, 'warn')
  assert.equal(up.sentence, 'Luka membesar 109% sejak kunjungan pertama')
  assert.equal(up.showBars, true)

  // Relatif sama
  const flat = buildH5Verdict([
    makeVisit({ id: 1, visit_index: 1, visit_date: '2026-10-01', area_pct: 10.0 }),
    makeVisit({
      id: 2,
      visit_index: 2,
      visit_date: '2026-10-10',
      area_pct: 9.8,
      pac: 2.0,
      pac_basis: 'relative',
      trend_status: 'Tren Stabil (Perubahan Minimal)',
    }),
  ])
  assert.equal(flat.badge?.label, 'Relatif sama')
  assert.equal(flat.badge?.tone, 'neutral')
  assert.equal(flat.sentence, 'Luas luka relatif sama dengan kunjungan pertama')

  // Mode cm² terkalibrasi
  const cal = buildH5Verdict([
    makeVisit({
      id: 1,
      visit_index: 1,
      visit_date: '2026-10-01',
      measure_mode: 'calibrated',
      area_pct: 10.0,
      area_cm2: 12.0,
    }),
    makeVisit({
      id: 2,
      visit_index: 2,
      visit_date: '2026-10-15',
      measure_mode: 'calibrated',
      area_pct: 6.5,
      area_cm2: 9.0,
      pac: 25.0,
      pac_basis: 'calibrated',
      trend_status: 'Tren Menurun (Area Luka Mengecil)',
    }),
  ])
  assert.equal(cal.showBars, true)
  assert.deepEqual(cal.barsParams, { awal: 12.0, sekarang: 9.0, unit: ' cm²' })

  // PAC null kondisi 1: luas kunjungan pertama 0%
  const pacNullZero = buildH5Verdict([
    makeVisit({ id: 1, visit_index: 1, visit_date: '2026-10-01', n_wound_px: 0, area_pct: 0.0 }),
    makeVisit({
      id: 2,
      visit_index: 2,
      visit_date: '2026-10-15',
      area_pct: 5.0,
      pac: null,
      trend_status: 'PAC tidak dapat dihitung',
    }),
  ])
  assert.equal(pacNullZero.kind, 'pac_null')
  assert.equal(pacNullZero.badge?.label, 'Belum ada pembanding')
  assert.equal(
    pacNullZero.sentence,
    'Belum bisa dibandingkan: luas luka kunjungan pertama terbaca 0%. Periksa foto pertama.',
  )
  assert.equal(pacNullZero.showBars, false)

  // PAC null kondisi 2: A0 > 0%, namun nilai PAC belum tersimpan
  const pacNullMissing = buildH5Verdict([
    makeVisit({ id: 1, visit_index: 1, visit_date: '2026-10-01', n_wound_px: 3000, area_pct: 5.0 }),
    makeVisit({ id: 2, visit_index: 2, visit_date: '2026-10-15', area_pct: 4.0, pac: null, trend_status: null }),
  ])
  assert.equal(pacNullMissing.kind, 'pac_null')
  assert.equal(
    pacNullMissing.sentence,
    'Belum bisa dibandingkan: hasil perbandingan belum tersimpan pada kunjungan terakhir.',
  )
  assert.equal(pacNullMissing.showBars, false)
})

test('pengurutan terbaru di atas tidak membalik target hapus kunjungan terakhir dan frasa perubahan benar', () => {
  const unsorted = [
    makeVisit({ id: 102, visit_index: 2, visit_date: '2026-10-17', pac: 25.4, trend_status: 'Tren Menurun (Area Luka Mengecil)' }),
    makeVisit({ id: 101, visit_index: 1, visit_date: '2026-10-03' }),
    makeVisit({ id: 103, visit_index: 3, visit_date: '2026-10-24', pac: -15.6, trend_status: 'Tren Meningkat (Area Luka Membesar)' }),
  ]

  const newestFirst = getVisitsNewestFirst(unsorted)
  assert.deepEqual(
    newestFirst.map((v) => v.visit_index),
    [3, 2, 1],
  )

  const deleteTarget = getLatestVisitForDeletion(unsorted)
  assert.equal(deleteTarget?.id, 103)
  assert.equal(deleteTarget?.visit_index, 3)

  assert.equal(formatVisitChangePhrase(unsorted[1]!, 1), '—')
  assert.equal(formatVisitChangePhrase(unsorted[0]!, 2), 'Mengecil 25%')
  assert.equal(formatVisitChangePhrase(unsorted[2]!, 3), 'Membesar 16%')
})

test('formatVisitDisplayArea memakai pembulatan 1 desimal identik dengan batang perbandingan', () => {
  const rel1 = makeVisit({ id: 1, visit_date: '2026-10-03', area_pct: 10.26 })
  const rel2 = makeVisit({ id: 2, visit_date: '2026-10-24', area_pct: 8.1 })
  const bars = buildAreaComparisonBars({ awal: 10.26, sekarang: 8.1, unit: '%' })
  assert.equal(formatVisitDisplayArea(rel1), bars[0]?.valueText)
  assert.equal(formatVisitDisplayArea(rel2), bars[1]?.valueText)
  assert.equal(formatVisitDisplayArea(rel1), '10,3%')
  assert.equal(formatVisitDisplayArea(rel2), '8,1%')

  const cal = makeVisit({
    id: 3,
    visit_date: '2026-10-15',
    measure_mode: 'calibrated',
    area_pct: 26.37,
    area_cm2: 32.44,
  })
  const calBars = buildAreaComparisonBars({ awal: 12.0, sekarang: 32.44, unit: ' cm²' })
  assert.equal(formatVisitDisplayArea(cal), calBars[1]?.valueText)
  assert.equal(formatVisitDisplayArea(cal), '32,4 cm²')

  const zero = makeVisit({ id: 4, visit_date: '2026-10-01', area_pct: 0 })
  assert.equal(formatVisitDisplayArea(zero), '0,0%')
})

test('filterH5DisplayWarnings menyembunyikan peringatan angka perubahan saat PAC null dan mempertahankan peringatan valid saat PAC ada', () => {
  const allCodes = ['DISTANCE_SENSITIVE', 'DISTANCE_LARGE', 'MIXED_BASIS', 'LOW_BASELINE']
  for (const code of allCodes) {
    assert.equal(isChangeDependentWarning(code), true)
  }
  assert.equal(isChangeDependentWarning('OTHER_NON_CHANGE_WARNING'), false)

  // Saat PAC null: seluruh peringatan terkait angka perubahan disembunyikan
  assert.deepEqual(filterH5DisplayWarnings(allCodes, 'relative', null), [])
  assert.deepEqual(filterH5DisplayWarnings(allCodes, 'calibrated', null), [])
  assert.deepEqual(filterH5DisplayWarnings(['MIXED_BASIS'], 'relative', undefined), [])

  // Saat PAC valid: peringatan tampil normal sesuai aturan basis PAC
  const relActive = filterH5DisplayWarnings(['DISTANCE_LARGE', 'MIXED_BASIS'], 'relative', -109.3)
  assert.deepEqual(
    relActive.map((w) => w.code),
    ['DISTANCE_LARGE', 'MIXED_BASIS'],
  )
  const calActive = filterH5DisplayWarnings(['DISTANCE_LARGE', 'LOW_BASELINE'], 'calibrated', 25.0)
  assert.deepEqual(
    calActive.map((w) => w.code),
    ['LOW_BASELINE'],
  )
})
