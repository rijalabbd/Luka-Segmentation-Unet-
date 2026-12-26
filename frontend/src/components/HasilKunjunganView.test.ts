import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const mocks = vi.hoisted(() => ({
  checkServerHealth: vi.fn(),
  fetchVisit: vi.fn(),
  fetchPatient: vi.fn(),
  fetchPatientVisits: vi.fn(),
  confirmVisit: vi.fn(),
  deleteVisit: vi.fn(),
}))

vi.mock('@/api/patients', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/api/patients')>()
  return {
    ...actual,
    checkServerHealth: mocks.checkServerHealth,
    fetchVisit: mocks.fetchVisit,
    fetchPatient: mocks.fetchPatient,
    fetchPatientVisits: mocks.fetchPatientVisits,
    confirmVisit: mocks.confirmVisit,
    deleteVisit: mocks.deleteVisit,
  }
})

import type { PatientSummary, VisitRecord } from '@/types/patient'
import HasilKunjunganView from '@/views/HasilKunjunganView.vue'

const SAMPLE_PATIENT: PatientSummary = {
  id: 'RM-0010',
  nama: 'Tn. D',
  umur: 52,
  jk: 'Laki-laki',
  lokasi: 'Telapak kaki kanan',
  n: 2,
  terakhir: '2026-10-17',
  status: 'meningkat',
  trend_status: 'meningkat',
  is_demo: false,
}

function makeVisit(overrides: Partial<VisitRecord> = {}): VisitRecord {
  return {
    id: 51,
    patient_id: 'RM-0010',
    visit_date: '2026-10-17',
    status: 'final',
    visit_index: 2,
    image_path: '/storage/rm10-v2.jpg',
    mask_path: '/storage/rm10-v2-mask.png',
    overlay_path: '/storage/rm10-v2-overlay.png',
    distance_confirmed: true,
    confirm_zero_area: false,
    n_wound_px: 17280,
    area_pct: 26.37,
    delta_area: 13.77,
    pac: -109.29,
    trend_status: 'Tren Meningkat (Area Luka Membesar)',
    measure_mode: 'relative',
    img_width_px: 256,
    img_height_px: 256,
    calib_x1: null,
    calib_y1: null,
    calib_x2: null,
    calib_y2: null,
    calib_length_cm: null,
    scale_cm_per_px: null,
    area_cm2: null,
    pac_rel: -109.29,
    pac_cm2: null,
    pac_basis: 'relative',
    warnings: [],
    preview: null,
    clinician_notes: 'Area luka bertambah dibanding kunjungan awal.',
    patient_narrative: 'Luka tampak lebih luas dari kunjungan pertama. Periksa kembali balutan.',
    narrative_source: 'llm',
    created_at: '2026-10-17T10:00:00Z',
    confirmed_at: '2026-10-17T10:05:00Z',
    ...overrides,
  }
}

const activeWrappers: VueWrapper[] = []

async function mountH4(visitId = '51') {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'beranda', component: { template: '<div>Beranda</div>' } },
      { path: '/pemeriksaan', name: 'pilih-pasien', component: { template: '<div>Pilih Pasien</div>' } },
      { path: '/pemeriksaan/:patientId/unggah', name: 'unggah-foto', component: { template: '<div>Unggah</div>' } },
      { path: '/kunjungan/:visitId', name: 'hasil-kunjungan', component: HasilKunjunganView },
      { path: '/pasien/:patientId', name: 'riwayat-pasien', component: { template: '<div>Riwayat</div>' } },
    ],
  })
  await router.push(`/kunjungan/${visitId}`)
  await router.isReady()

  const wrapper = mount(HasilKunjunganView, {
    global: { plugins: [router] },
  })
  activeWrappers.push(wrapper)
  await flushPromises()
  return { wrapper, router }
}

describe('HasilKunjunganView (H4)', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    Object.defineProperty(window, 'matchMedia', {
      writable: true,
      value: vi.fn().mockImplementation((query: string) => ({
        matches: false,
        media: query,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      })),
    })

    mocks.checkServerHealth.mockResolvedValue({
      status: 'ok',
      mode: 'cpu',
      label: 'CPU',
      short_label: 'CPU',
    })
    mocks.fetchPatient.mockResolvedValue({ ...SAMPLE_PATIENT })
    mocks.fetchPatientVisits.mockResolvedValue([
      makeVisit({ id: 50, visit_index: 1, visit_date: '2026-10-01', area_pct: 12.6, pac: null, trend_status: 'baseline' }),
      makeVisit({ id: 51, visit_index: 2, visit_date: '2026-10-17' }),
    ])
  })

  afterEach(() => {
    while (activeWrappers.length > 0) {
      activeWrappers.pop()?.unmount()
    }
  })

  it('kunjungan lanjutan final: menampilkan latar bersih tanpa dekorasi latar, #pacCard, tab narasi, dan navigasi akhir', async () => {
    mocks.fetchVisit.mockResolvedValueOnce(makeVisit())
    const { wrapper } = await mountH4('51')

    expect(wrapper.find('.h4-bg-decor').exists()).toBe(false)

    expect(wrapper.find('#chip').text()).toBe('Tersimpan')
    expect(wrapper.find('#pacCard').exists()).toBe(true)
    expect(wrapper.find('#tabsCard').exists()).toBe(true)
    expect(wrapper.find('#clinicianNotesText').text()).toContain('Area luka bertambah')

    await wrapper.find('#tab-pasien').trigger('click')
    await flushPromises()
    expect(wrapper.find('#patientNarrativeText').text()).toContain('Luka tampak lebih luas')

    expect(wrapper.find('#btnNextPatient').attributes('href')).toBe('/pemeriksaan')
    expect(wrapper.find('#btnHistory').attributes('href')).toBe('/pasien/RM-0010')
    expect(wrapper.find('#crumbBackLink').attributes('href')).toBe('/pasien/RM-0010')
    expect(wrapper.find('#crumbBackLink').text()).toContain('Kembali ke Riwayat RM-0010')
  })

  it('kunjungan draf: menandai .is-draft, menampilkan banner draf, kalibrasi penggaris, dan membuka modal simpan', async () => {
    mocks.fetchVisit.mockResolvedValueOnce(
      makeVisit({
        id: 60,
        status: 'draft',
        visit_index: null,
        pac: null,
        trend_status: null,
        clinician_notes: null,
        patient_narrative: null,
        narrative_source: null,
        preview: {
          is_baseline: false,
          pac_basis: 'relative',
          delta_area: 13.77,
          pac: -109.29,
          pac_rel: -109.29,
          pac_cm2: null,
          trend_status: 'Tren Meningkat (Area Luka Membesar)',
          warnings: [],
        },
      }),
    )

    const { wrapper } = await mountH4('60')

    expect(wrapper.find('.h4-bg-decor').exists()).toBe(false)
    expect(wrapper.find('#crumbBackLink').attributes('href')).toBe('/pemeriksaan/RM-0010/unggah')
    expect(wrapper.find('#crumbBackLink').text()).toContain('Kembali ke Unggah Foto')
    expect(wrapper.find('#bannerBox .banner.draft').exists()).toBe(true)
    expect(wrapper.find('#pacCard').exists()).toBe(true)
    expect(wrapper.find('#calbox').exists()).toBe(true)
    expect(wrapper.find('#tabsCard').exists()).toBe(false)

    await wrapper.find('#bSave').trigger('click')
    await flushPromises()
    expect(wrapper.find('#mSave').exists()).toBe(true)
    expect(wrapper.find('#doSave').exists()).toBe(true)
  })

  it('kunjungan awal final dan toggle garis luka memperbarui .is-overlay-off', async () => {
    mocks.fetchVisit.mockResolvedValueOnce(
      makeVisit({
        id: 50,
        visit_index: 1,
        visit_date: '2026-10-01',
        area_pct: 12.6,
        delta_area: null,
        pac: null,
        pac_rel: null,
        pac_basis: null,
        trend_status: 'baseline',
        clinician_notes: null,
        patient_narrative: null,
        narrative_source: null,
      }),
    )

    const { wrapper } = await mountH4('50')

    expect(wrapper.find('#visitMeta').text()).toContain('Kunjungan ke-1')
    expect(wrapper.find('#bannerBox .banner.base').exists()).toBe(true)
    expect(wrapper.find('#areaVal').text()).toBe('12,6%')
    expect(wrapper.find('#tabsCard').exists()).toBe(false)
    expect(wrapper.find('#baselineWoundCareGuide').exists()).toBe(true)
    expect(wrapper.find('#baselineWoundCareGuide').text()).toContain('Panduan Umum Perawatan Luka')

    expect(wrapper.find('.h4-bg-decor').exists()).toBe(false)
    await wrapper.find('#toggle-mask-overlay').setValue(false)
    await flushPromises()
    expect(wrapper.find('#imgSegmentation').attributes('alt')).not.toContain('garis hijau')
  })

  it('safeguard area 0,0%: baseline menonaktifkan tombol simpan; follow-up mewajibkan centang konfirmasi eksplisit', async () => {
    mocks.fetchPatientVisits.mockResolvedValueOnce([])
    mocks.fetchVisit.mockResolvedValueOnce(
      makeVisit({
        id: 70,
        status: 'draft',
        visit_index: null,
        n_wound_px: 0,
        area_pct: 0,
        preview: {
          is_baseline: true,
          pac_basis: null,
          delta_area: null,
          pac: null,
          pac_rel: null,
          pac_cm2: null,
          trend_status: null,
          warnings: [],
        },
      }),
    )
    const { wrapper: baseZero } = await mountH4('70')
    expect((baseZero.find('#bSave').element as HTMLButtonElement).disabled).toBe(true)
    expect(baseZero.find('#bannerBox').text()).toContain('0,0%')

    mocks.fetchVisit.mockResolvedValueOnce(
      makeVisit({
        id: 71,
        status: 'draft',
        visit_index: null,
        n_wound_px: 0,
        area_pct: 0,
        preview: {
          is_baseline: false,
          pac_basis: 'relative',
          delta_area: -12.6,
          pac: 100,
          pac_rel: 100,
          pac_cm2: null,
          trend_status: 'Tren Menurun (Area Luka Mengecil)',
          warnings: [],
        },
      }),
    )
    const confirmedZeroVisit = makeVisit({
      id: 71,
      status: 'final',
      visit_index: 2,
      n_wound_px: 0,
      area_pct: 0,
      confirm_zero_area: true,
      pac: 100,
    })
    mocks.confirmVisit.mockResolvedValueOnce(confirmedZeroVisit)

    const { wrapper: followZero } = await mountH4('71')
    expect(followZero.find('#zeroAreaNotice').exists()).toBe(true)
    expect((followZero.find('#bSave').element as HTMLButtonElement).disabled).toBe(false)

    await followZero.find('#bSave').trigger('click')
    await flushPromises()
    expect(followZero.find('#zeroAreaWarn').exists()).toBe(true)
    expect((followZero.find('#doSave').element as HTMLButtonElement).disabled).toBe(true)

    await followZero.find('#confirmZeroAreaCheck').setValue(true)
    await flushPromises()
    expect((followZero.find('#doSave').element as HTMLButtonElement).disabled).toBe(false)

    await followZero.find('#doSave').trigger('click')
    await flushPromises()
    expect(mocks.confirmVisit).toHaveBeenCalledWith(71, true)
  })

  it('peringatan kalibrasi belum diterapkan muncul di modal simpan dan salin narasi punya fallback non-HTTPS', async () => {
    mocks.fetchVisit.mockResolvedValueOnce(
      makeVisit({
        id: 72,
        status: 'draft',
        visit_index: null,
        preview: {
          is_baseline: false,
          pac_basis: 'relative',
          delta_area: 13.77,
          pac: -109.29,
          pac_rel: -109.29,
          pac_cm2: null,
          trend_status: 'Tren Meningkat (Area Luka Membesar)',
          warnings: [],
        },
      }),
    )
    const { wrapper: draftWrap } = await mountH4('72')
    await draftWrap.find('#calbox > summary').trigger('click')
    await flushPromises()
    await draftWrap.find('#calX1').setValue('50')
    await flushPromises()

    await draftWrap.find('#bSave').trigger('click')
    await flushPromises()
    expect(draftWrap.find('#unsavedCalibWarn').exists()).toBe(true)

    // Test clipboard fallback via execCommand pada kunjungan final
    const origClipboard = Object.getOwnPropertyDescriptor(navigator, 'clipboard')
    const origExecCommand = document.execCommand
    Object.defineProperty(navigator, 'clipboard', {
      value: undefined,
      configurable: true,
    })
    document.execCommand = vi.fn().mockReturnValue(true)
    try {
      mocks.fetchVisit.mockResolvedValueOnce(makeVisit({ id: 73, status: 'final' }))
      const { wrapper: finalWrap } = await mountH4('73')

      await finalWrap.find('#btnCopyClinician').trigger('click')
      await flushPromises()
      expect(document.execCommand).toHaveBeenCalledWith('copy')
      expect(finalWrap.find('.toast').text()).toContain('disalin')
    } finally {
      if (origClipboard) Object.defineProperty(navigator, 'clipboard', origClipboard)
      document.execCommand = origExecCommand
    }
  })

  it('menolak visitId non-integer seperti 1.5 sebelum memanggil API', async () => {
    const { wrapper } = await mountH4('1.5')
    expect(mocks.fetchVisit).not.toHaveBeenCalled()
    expect(wrapper.find('#load-error-banner').text()).toContain('ID kunjungan tidak valid')
  })

  it('toast notifikasi tetap tampil minimal 4,5 detik sebelum menutup otomatis', async () => {
    vi.useFakeTimers()
    const origClipboard = Object.getOwnPropertyDescriptor(navigator, 'clipboard')
    const origExecCommand = document.execCommand
    Object.defineProperty(navigator, 'clipboard', { value: undefined, configurable: true })
    document.execCommand = vi.fn().mockReturnValue(true)
    try {
      mocks.fetchVisit.mockResolvedValueOnce(makeVisit({ id: 74, status: 'final' }))
      const { wrapper } = await mountH4('74')

      await wrapper.find('#btnCopyClinician').trigger('click')
      await flushPromises()
      expect(wrapper.find('.toast').exists()).toBe(true)

      await vi.advanceTimersByTimeAsync(3900)
      expect(wrapper.find('.toast').exists()).toBe(true)

      await vi.advanceTimersByTimeAsync(1500)
      expect(wrapper.find('.toast').exists()).toBe(false)
    } finally {
      vi.useRealTimers()
      if (origClipboard) Object.defineProperty(navigator, 'clipboard', origClipboard)
      document.execCommand = origExecCommand
    }
  })
})
