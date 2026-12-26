import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { PatientSummary, VisitRecord } from '@/types/patient'

const mocks = vi.hoisted(() => ({
  checkServerHealth: vi.fn(),
  fetchPatient: vi.fn(),
  fetchPatientVisits: vi.fn(),
  deleteVisit: vi.fn(),
  deletePatient: vi.fn(),
}))

vi.mock('@/api/patients', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/api/patients')>()
  return {
    ...actual,
    checkServerHealth: mocks.checkServerHealth,
    fetchPatient: mocks.fetchPatient,
    fetchPatientVisits: mocks.fetchPatientVisits,
    deleteVisit: mocks.deleteVisit,
    deletePatient: mocks.deletePatient,
  }
})

import { ApiError } from '@/api/patients'
import RiwayatPasienView from '@/views/RiwayatPasienView.vue'

const FORBIDDEN_OUTSIDE_DETAILS =
  /\b(PAC|pp|Baseline|baseline|LIFO|Last-In First-Out|Basis Relatif|Terkalibrasi|Titik Acuan|Terkunci|segmentasi|masker|longitudinal|backend|HTTP)\b|A₀|ΔA/i

const activeWrappers: VueWrapper[] = []

function makePatient(overrides: Partial<PatientSummary> = {}): PatientSummary {
  return {
    id: 'RM-0012',
    nama: 'Tn. S',
    umur: 54,
    jk: 'Laki-laki',
    lokasi: 'Telapak kaki kanan',
    n: 3,
    terakhir: '24 Okt 2026',
    status: 'menurun',
    trend_status: 'Tren Menurun (Area Luka Mengecil)',
    is_demo: false,
    ...overrides,
  }
}

function makeVisit(overrides: Partial<VisitRecord> & { id: number; visit_date: string }): VisitRecord {
  return {
    patient_id: 'RM-0012',
    status: 'final',
    visit_index: 1,
    image_path: null,
    mask_path: null,
    overlay_path: null,
    distance_confirmed: true,
    confirm_zero_area: false,
    n_wound_px: 3000,
    area_pct: 10.26,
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
    created_at: '2026-10-03T00:00:00Z',
    confirmed_at: '2026-10-03T00:00:00Z',
    ...overrides,
  }
}

async function mountH5(patientId = 'RM-0012') {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: { template: '<div>Home</div>' } },
      { path: '/pemeriksaan', component: { template: '<div>Pasien</div>' } },
      { path: '/pemeriksaan/:patientId/unggah', component: { template: '<div>Unggah</div>' } },
      { path: '/kunjungan/:visitId', component: { template: '<div>Hasil</div>' } },
      { path: '/pasien/:patientId', name: 'riwayat-pasien', component: RiwayatPasienView },
    ],
  })
  await router.push(`/pasien/${patientId}`)
  await router.isReady()

  const wrapper = mount(RiwayatPasienView, {
    global: { plugins: [router] },
  })
  activeWrappers.push(wrapper)
  await flushPromises()
  return { wrapper, router }
}

function textOutsideDetails(wrapper: VueWrapper): string {
  const clone = wrapper.element.cloneNode(true) as HTMLElement
  clone.querySelectorAll('details').forEach((d) => d.remove())
  return clone.textContent ?? ''
}

describe('RiwayatPasienView (H5)', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mocks.checkServerHealth.mockResolvedValue({
      status: 'ok',
      mode: 'cpu',
      label: 'CPU',
      short_label: 'CPU',
    })
  })

  afterEach(() => {
    while (activeWrappers.length > 0) {
      activeWrappers.pop()?.unmount()
    }
  })

  it('3 kunjungan (RM-0012, foto NULL): urutan terbaru di atas, detail tertutup, dan bebas kata terlarang', async () => {
    const visits = [
      makeVisit({ id: 101, visit_index: 1, visit_date: '2026-10-03', area_pct: 10.26 }),
      makeVisit({
        id: 102,
        visit_index: 2,
        visit_date: '2026-10-17',
        area_pct: 7.65,
        delta_area: -2.61,
        pac: 25.44,
        pac_rel: 25.44,
        pac_basis: 'relative',
        trend_status: 'Tren Menurun (Area Luka Mengecil)',
      }),
      makeVisit({
        id: 103,
        visit_index: 3,
        visit_date: '2026-10-24',
        area_pct: 8.1,
        delta_area: -2.16,
        pac: 21.05,
        pac_rel: 21.05,
        pac_basis: 'relative',
        trend_status: 'Tren Menurun (Area Luka Mengecil)',
      }),
    ]
    mocks.fetchPatient.mockResolvedValue(makePatient())
    mocks.fetchPatientVisits.mockResolvedValue(visits)

    const { wrapper } = await mountH5('RM-0012')

    expect(wrapper.find('.h5-bg-decor').exists()).toBe(false)

    expect(wrapper.text()).toContain('Luka mengecil 21% sejak kunjungan pertama')
    expect(wrapper.find('.verdict-block .badge.good').text()).toContain('Terlihat mengecil')
    expect(wrapper.find('.bars').exists()).toBe(true)
    expect(wrapper.find('#t-chart').text()).toBe('Perkembangan luas luka')

    // Foto NULL -> placeholder tampil tanpa <img> rusak
    expect(wrapper.findAll('img.visit-thumb')).toHaveLength(0)
    expect(wrapper.findAll('.thumb-placeholder').length).toBeGreaterThanOrEqual(3)

    // Urutan terbaru di atas: Kunjungan 3 pertama, judul tanpa teks sr-only peringatan
    const mobileLinks = wrapper.findAll('.visit-list-mobile .v-link').map((el) => el.text())
    expect(mobileLinks).toEqual([
      'Kunjungan 3 · 24 Okt 2026',
      'Kunjungan 2 · 17 Okt 2026',
      'Kunjungan 1 · 03 Okt 2026',
    ])

    // Angka di daftar memakai 1 desimal seragam dengan batang, sedangkan Detail pengukuran tetap 2 desimal
    expect(wrapper.findAll('.visit-list-mobile .v-area').map((el) => el.text())).toEqual([
      '8,1%',
      '7,7%',
      '10,3%',
    ])
    expect(wrapper.findAll('.visit-table-desktop td.num').map((el) => el.text())).toEqual([
      '8,1%',
      '7,7%',
      '10,3%',
    ])

    // Titik K1 pada grafik tidak merender teks "Awal" ganda di atas titik, namun aria-label tetap lengkap
    const k1Group = wrapper.findAll('g.pt')[0]
    expect(k1Group?.attributes('aria-label')).toContain('titik awal')
    expect(wrapper.findAll('g.pt text.vl').map((el) => el.text())).toEqual(['+25%', '+21%'])

    // Bebas istilah teknis di luar Detail pengukuran
    expect(textOutsideDetails(wrapper)).not.toMatch(FORBIDDEN_OUTSIDE_DETAILS)

    // Detail pengukuran tertutup by default namun menyimpan seluruh field lama dengan 2 desimal
    const details = wrapper.find('#detailPengukuran')
    expect(details.exists()).toBe(true)
    expect((details.element as HTMLDetailsElement).open).toBe(false)
    const detailText = details.text()
    expect(detailText).toContain('10,26%')
    expect(detailText).toContain('7,65%')
    expect(detailText).toContain('8,10%')
    expect(detailText).toContain('PAC = (A₀ − Aₜ) / A₀ × 100%')
    for (const col of ['Mode ukur', 'Luas', 'A₀', 'PAC', 'ΔA', 'Skala s', 'Peringatan']) {
      expect(detailText).toContain(col)
    }
    expect(detailText).toContain('Basis Relatif %')
    expect(detailText).toContain('Titik Acuan (A₀)')
  })

  it('2 kunjungan membesar + peringatan + thumbnail (RM-0010): memakai lencana .warn dan ikon peringatan di baris judul', async () => {
    const visits = [
      makeVisit({
        id: 50,
        patient_id: 'RM-0010',
        visit_index: 1,
        visit_date: '2026-10-03',
        image_path: 'uploads/a.jpg',
        area_pct: 12.6,
      }),
      makeVisit({
        id: 51,
        patient_id: 'RM-0010',
        visit_index: 2,
        visit_date: '2026-10-17',
        image_path: 'uploads/b.jpg',
        area_pct: 26.37,
        delta_area: 13.77,
        pac: -109.3,
        pac_rel: -109.3,
        pac_basis: 'relative',
        trend_status: 'Tren Meningkat (Area Luka Membesar)',
        warnings: ['DISTANCE_SENSITIVE'],
      }),
    ]
    mocks.fetchPatient.mockResolvedValue(
      makePatient({
        id: 'RM-0010',
        nama: 'Tn. D',
        n: 2,
        status: 'meningkat',
        trend_status: 'Tren Meningkat (Area Luka Membesar)',
      }),
    )
    mocks.fetchPatientVisits.mockResolvedValue(visits)

    const { wrapper } = await mountH5('RM-0010')

    expect(wrapper.find('.verdict-block .badge.warn').exists()).toBe(true)
    expect(wrapper.find('.tag.danger').exists()).toBe(false)
    expect(wrapper.find('.summary-bars-wrap').exists()).toBe(true)
    expect(wrapper.text()).toContain('Luka membesar 109% sejak kunjungan pertama')
    expect(wrapper.text()).toContain('Foto tanpa penggaris: beda jarak bisa menggeser angka ini. Cek ulang dengan overlay.')
    expect(wrapper.find('.visit-list-mobile .v-title-row .warn-icon-title').exists()).toBe(true)
    expect(wrapper.find('.visit-list-mobile .v-meta-row .warn-icon').exists()).toBe(false)
    expect(wrapper.find('.visit-list-mobile .v-link .sr').text()).toContain('Peringatan:')
    expect(wrapper.findAll('.visit-list-mobile img.visit-thumb').map((i) => i.attributes('alt'))).toEqual([
      'Foto luka kunjungan 2',
      'Foto luka kunjungan 1',
    ])
    expect(textOutsideDetails(wrapper)).not.toMatch(FORBIDDEN_OUTSIDE_DETAILS)
  })

  it('1 kunjungan (RM-0016): tampil lencana Kunjungan pertama, grafik dan batang disembunyikan', async () => {
    mocks.fetchPatient.mockResolvedValue(
      makePatient({
        id: 'RM-0016',
        nama: 'Ny. K',
        n: 1,
        status: 'baseline',
        trend_status: 'Kunjungan awal (baseline)',
      }),
    )
    mocks.fetchPatientVisits.mockResolvedValue([
      makeVisit({ id: 49, patient_id: 'RM-0016', visit_index: 1, visit_date: '2026-10-10' }),
    ])

    const { wrapper } = await mountH5('RM-0016')

    expect(wrapper.find('.verdict-block .badge').text()).toContain('Kunjungan pertama')
    expect(wrapper.text()).toContain('Perbandingan tersedia mulai kunjungan kedua.')
    expect(wrapper.find('.bars').exists()).toBe(false)
    expect(wrapper.find('#t-chart').exists()).toBe(false)
    expect(textOutsideDetails(wrapper)).not.toMatch(FORBIDDEN_OUTSIDE_DETAILS)
  })

  it('0 kunjungan (RM-0888): tanpa lencana, tanpa grafik, tanpa detail pengukuran', async () => {
    mocks.fetchPatient.mockResolvedValue(
      makePatient({
        id: 'RM-0888',
        nama: 'Tn. Kosong',
        n: 0,
        terakhir: 'Belum ada',
        status: 'belum_ada',
        trend_status: 'Belum ada kunjungan',
      }),
    )
    mocks.fetchPatientVisits.mockResolvedValue([])

    const { wrapper } = await mountH5('RM-0888')

    expect(wrapper.find('.verdict-block .badge').exists()).toBe(false)
    expect(wrapper.text()).toContain('Belum ada kunjungan.')
    expect(wrapper.text()).toContain('Belum ada kunjungan tersimpan.')
    expect(wrapper.find('#t-chart').exists()).toBe(false)
    expect(wrapper.find('#detailPengukuran').exists()).toBe(false)
    expect(textOutsideDetails(wrapper)).not.toMatch(FORBIDDEN_OUTSIDE_DETAILS)
  })

  it('PAC null (A0 = 0%): tampil alasan awam, lencana Belum ada pembanding, grafik & batang disembunyikan', async () => {
    mocks.fetchPatient.mockResolvedValue(
      makePatient({
        id: 'RM-0889',
        nama: 'Ny. Nol',
        n: 2,
        status: 'tidak_dapat_dihitung',
        trend_status: 'PAC tidak dapat dihitung',
      }),
    )
    mocks.fetchPatientVisits.mockResolvedValue([
      makeVisit({ id: 201, patient_id: 'RM-0889', visit_index: 1, visit_date: '2026-10-01', n_wound_px: 0, area_pct: 0 }),
      makeVisit({
        id: 202,
        patient_id: 'RM-0889',
        visit_index: 2,
        visit_date: '2026-10-15',
        measure_mode: 'calibrated',
        area_pct: 12.0,
        area_cm2: 32.4,
        pac: null,
        pac_basis: 'relative',
        warnings: ['MIXED_BASIS', 'DISTANCE_LARGE'],
        trend_status: 'PAC tidak dapat dihitung',
      }),
    ])

    const { wrapper } = await mountH5('RM-0889')

    expect(wrapper.find('.verdict-block .badge').text()).toContain('Belum ada pembanding')
    expect(wrapper.text()).toContain(
      'Belum bisa dibandingkan: luas luka kunjungan pertama terbaca 0%. Periksa foto pertama.',
    )
    // Peringatan angka perubahan disembunyikan di kartu ringkasan dan baris kunjungan saat PAC null
    expect(wrapper.findAll('.warning-line')).toHaveLength(0)
    expect(wrapper.findAll('.warn-icon')).toHaveLength(0)
    expect(wrapper.find('.bars').exists()).toBe(false)
    expect(wrapper.find('#t-chart').exists()).toBe(false)
    expect(textOutsideDetails(wrapper)).not.toMatch(FORBIDDEN_OUTSIDE_DETAILS)
  })

  it('klik Hapus saat daftar dibalik tetap menargetkan kunjungan indeks tertinggi', async () => {
    const visits = [
      makeVisit({ id: 101, visit_index: 1, visit_date: '2026-10-03', area_pct: 10.26 }),
      makeVisit({ id: 102, visit_index: 2, visit_date: '2026-10-17', area_pct: 7.65, pac: 25.4 }),
      makeVisit({ id: 103, visit_index: 3, visit_date: '2026-10-24', area_pct: 8.1, pac: 21.1 }),
    ]
    mocks.fetchPatient.mockResolvedValue(makePatient())
    mocks.fetchPatientVisits.mockResolvedValue(visits)
    mocks.deleteVisit.mockResolvedValue(undefined)

    const { wrapper } = await mountH5('RM-0012')

    await wrapper.find('.visit-list-mobile .btn-del-inline').trigger('click')
    await flushPromises()

    expect(wrapper.find('#mv-t').text()).toBe('Hapus Kunjungan Terakhir?')
    expect(wrapper.find('#mv-d').text()).toContain('Kunjungan ke-3 (24 Okt 2026)')
    expect(wrapper.find('#mv-log').text()).toBe('Setelah dihapus, Kunjungan ke-2 menjadi kunjungan terakhir.')
    expect(textOutsideDetails(wrapper)).not.toMatch(FORBIDDEN_OUTSIDE_DETAILS)

    await wrapper.find('#doDeleteVisit').trigger('click')
    await flushPromises()
    expect(mocks.deleteVisit).toHaveBeenCalledWith(103)
  })

  it('keadaan galat offline & 404 serta skeleton memuat tampil benar tanpa Tambah Kunjungan', async () => {
    // Loading state
    let resolvePatient!: (v: PatientSummary) => void
    mocks.fetchPatient.mockReturnValueOnce(new Promise<PatientSummary>((r) => { resolvePatient = r }))
    mocks.fetchPatientVisits.mockResolvedValue([])
    const loadingMount = await mountH5('RM-0012')
    expect(loadingMount.wrapper.find('#loadingSkeleton').exists()).toBe(true)
    expect(loadingMount.wrapper.text()).toContain('Memuat riwayat...')
    resolvePatient(makePatient())
    await flushPromises()

    // Server offline
    mocks.fetchPatient.mockRejectedValueOnce(new ApiError(0, 'offline'))
    mocks.fetchPatientVisits.mockRejectedValueOnce(new ApiError(0, 'offline'))
    const offlineMount = await mountH5('RM-0012')
    expect(offlineMount.wrapper.find('#load-error-banner').text()).toContain('Riwayat belum bisa dimuat')
    expect(offlineMount.wrapper.find('#load-error-banner').text()).toContain('Tidak bisa terhubung ke server.')
    expect(offlineMount.wrapper.find('#load-error-banner button').text()).toBe('Coba lagi')
    expect(offlineMount.wrapper.find('#btnNewVisit').exists()).toBe(false)
    expect(textOutsideDetails(offlineMount.wrapper)).not.toMatch(FORBIDDEN_OUTSIDE_DETAILS)

    // 404
    mocks.fetchPatient.mockRejectedValueOnce(new ApiError(404, 'Not found'))
    mocks.fetchPatientVisits.mockRejectedValueOnce(new ApiError(404, 'Not found'))
    const notFoundMount = await mountH5('RM-9999')
    expect(notFoundMount.wrapper.find('#load-error-banner').text()).toContain('Pasien tidak ditemukan.')
    expect(notFoundMount.wrapper.find('#load-error-banner').text()).toContain('Kembali ke daftar pasien')
    expect(notFoundMount.wrapper.find('#load-error-banner').text()).not.toContain('Coba lagi')
    expect(notFoundMount.wrapper.find('#btnNewVisit').exists()).toBe(false)
    expect(textOutsideDetails(notFoundMount.wrapper)).not.toMatch(FORBIDDEN_OUTSIDE_DETAILS)
  })
})
