import assert from 'node:assert/strict'
import test from 'node:test'
import {
  buildActiveWarnings,
  buildAreaComparisonBars,
  formatPatientTrendBadge,
  formatTrendSummary,
  getTrendCssClass,
  suggestNextRmCode,
} from './visitWarnings.ts'

test('formatTrendSummary memetakan status tren ke bahasa awam tanpa tanda +/- pada judul', () => {
  const down = formatTrendSummary('Tren Menurun (Mengecil)', 68.24)
  assert.equal(down.cssClass, 'down')
  assert.equal(down.arrow, '↓')
  assert.equal(down.label, 'Terlihat mengecil')
  assert.equal(down.unsignedPctText, '68,2%')
  assert.equal(down.headline, 'Terlihat mengecil 68,2%')

  const up = formatTrendSummary('Tren Meningkat (Membesar)', -109.34)
  assert.equal(up.cssClass, 'up')
  assert.equal(up.arrow, '↑')
  assert.equal(up.label, 'Terlihat membesar')
  assert.equal(up.unsignedPctText, '109,3%')
  assert.equal(up.headline, 'Terlihat membesar 109,3%')

  const flat = formatTrendSummary('Tren Stabil', -2.14)
  assert.equal(flat.cssClass, 'flat')
  assert.equal(flat.arrow, '→')
  assert.equal(flat.label, 'Relatif sama')
  assert.equal(flat.unsignedPctText, '2,1%')
  assert.equal(flat.headline, 'Relatif sama 2,1%')

  const na = formatTrendSummary('PAC tidak dapat dihitung', null)
  assert.equal(na.cssClass, 'na')
  assert.equal(na.headline, 'Perubahan belum dapat dihitung')
})

test('getTrendCssClass mengenali status backend maupun label frontend', () => {
  assert.equal(getTrendCssClass('Tren Menurun (Mengecil)'), 'down')
  assert.equal(getTrendCssClass('Tren Meningkat (Membesar)'), 'up')
  assert.equal(getTrendCssClass('Tren Stabil'), 'flat')
})

test('buildActiveWarnings memadatkan peringatan jarak tanpa duplikasi dan tanpa kata terlarang', () => {
  const forbidden = /\b(membaik|memburuk|sembuh|parah)\b|A₀|Aₜ|ΔA/i

  const relWarnings = buildActiveWarnings(
    ['DISTANCE_SENSITIVE', 'DISTANCE_LARGE', 'LOW_BASELINE'],
    'relative',
  )
  assert.equal(relWarnings.length, 2)
  assert.equal(
    relWarnings[0]?.text,
    'Foto tanpa penggaris: beda jarak bisa menggeser angka ini. Cek ulang dengan overlay.',
  )
  assert.equal(relWarnings[1]?.title, 'Luas awal sangat kecil')
  for (const w of relWarnings) {
    assert.doesNotMatch(w.title, forbidden)
    assert.doesNotMatch(w.text, forbidden)
  }

  const calWarnings = buildActiveWarnings(['DISTANCE_LARGE', 'MIXED_BASIS'], 'calibrated')
  assert.equal(calWarnings.length, 1)
  assert.equal(calWarnings[0]?.code, 'MIXED_BASIS')
})

test('buildAreaComparisonBars menghitung skala dengan lantai 5% dan 2,0 cm² serta format 1 desimal berkoma', () => {
  const smallBars = buildAreaComparisonBars({ awal: 0.4, sekarang: 0.4, unit: '%' })
  assert.equal(smallBars.length, 2)
  assert.equal(smallBars[0]?.valueText, '0,4%')
  assert.equal(smallBars[0]?.widthPct, 8)
  assert.equal(smallBars[1]?.valueText, '0,4%')
  assert.equal(smallBars[1]?.widthPct, 8)

  const bars = buildAreaComparisonBars({ awal: 12.6, sekarang: 26.4, unit: '%' })
  assert.equal(bars.length, 2)
  assert.equal(bars[0]?.label, 'Awal')
  assert.equal(bars[0]?.valueText, '12,6%')
  assert.equal(bars[1]?.label, 'Sekarang')
  assert.equal(bars[1]?.valueText, '26,4%')
  assert.equal(bars[1]?.widthPct, 100)
  assert.ok(bars[0]!.widthPct > 47 && bars[0]!.widthPct < 48)

  const cm2Small = buildAreaComparisonBars({ awal: 0.4, sekarang: 0.4, unit: ' cm²' })
  assert.equal(cm2Small[0]?.valueText, '0,4 cm²')
  assert.equal(cm2Small[0]?.widthPct, 20)

  const zeroBars = buildAreaComparisonBars({ awal: 4.0, sekarang: 0, unit: ' cm²' })
  assert.equal(zeroBars[0]?.valueText, '4,0 cm²')
  assert.equal(zeroBars[0]?.widthPct, 100)
  assert.equal(zeroBars[1]?.valueText, '0,0 cm²')
  assert.equal(zeroBars[1]?.widthPct, 0)
})

test('formatPatientTrendBadge memetakan 6 status ke bahasa awam seragam tanpa istilah teknis', () => {
  const cases: Array<[string | null | undefined, string]> = [
    ['menurun', 'Terlihat mengecil'],
    ['stabil', 'Relatif sama'],
    ['meningkat', 'Terlihat membesar'],
    ['tidak_dapat_dihitung', 'Belum ada pembanding'],
    ['baseline', 'Kunjungan pertama'],
    ['belum_ada', 'Belum ada kunjungan'],
    ['Tren Menurun (Mengecil)', 'Terlihat mengecil'],
    ['Tren Stabil', 'Relatif sama'],
    ['Tren Meningkat (Membesar)', 'Terlihat membesar'],
    ['PAC tidak dapat dihitung', 'Belum ada pembanding'],
    ['Kunjungan awal (baseline)', 'Kunjungan pertama'],
    [null, 'Belum ada kunjungan'],
  ]

  const banned = /\b(pac|baseline)\b|tren menurun|tren meningkat|tren stabil/i
  for (const [input, expected] of cases) {
    const out = formatPatientTrendBadge(input)
    assert.equal(out, expected)
    assert.doesNotMatch(out, banned)
  }
})

test('suggestNextRmCode menyarankan nomor RM berikutnya yang belum terpakai', () => {
  assert.equal(suggestNextRmCode([]), 'RM-0001')
  assert.equal(suggestNextRmCode(['RM-0010', 'RM-0024', 'RM-0099']), 'RM-0025')
  assert.equal(suggestNextRmCode(['RM-0024', 'RM-0025', 'RM-0099']), 'RM-0026')
  assert.equal(suggestNextRmCode(['rm-0089', 'RM-0090']), 'RM-0091')
  assert.equal(suggestNextRmCode(['RM-0098', 'RM-0099']), 'RM-0100')
})
