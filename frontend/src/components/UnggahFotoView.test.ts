import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const mocks = vi.hoisted(() => ({
  checkServerHealth: vi.fn(),
  fetchPatient: vi.fn(),
  fetchPatientVisits: vi.fn(),
  fetchDemoSamplePhoto: vi.fn(),
  createDraftVisit: vi.fn(),
  deleteVisit: vi.fn(),
}))

vi.mock('@/api/patients', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/api/patients')>()
  return {
    ...actual,
    checkServerHealth: mocks.checkServerHealth,
    fetchPatient: mocks.fetchPatient,
    fetchPatientVisits: mocks.fetchPatientVisits,
    fetchDemoSamplePhoto: mocks.fetchDemoSamplePhoto,
    createDraftVisit: mocks.createDraftVisit,
    deleteVisit: mocks.deleteVisit,
  }
})

import type { PatientSummary, VisitRecord } from '@/types/patient'
import UnggahFotoView from '@/views/UnggahFotoView.vue'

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
    id: 1,
    patient_id: 'RM-0010',
    visit_date: '2026-10-01',
    status: 'final',
    visit_index: 1,
    image_path: '/storage/rm10-v1.jpg',
    mask_path: '/storage/rm10-v1-mask.png',
    overlay_path: '/storage/rm10-v1-overlay.png',
    distance_confirmed: true,
    confirm_zero_area: false,
    n_wound_px: 3000,
    area_pct: 4.5,
    delta_area: null,
    pac: null,
    trend_status: 'baseline',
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
    pac_rel: null,
    pac_cm2: null,
    pac_basis: null,
    warnings: null,
    preview: null,
    clinician_notes: null,
    patient_narrative: null,
    narrative_source: null,
    created_at: '2026-10-01T10:00:00Z',
    confirmed_at: '2026-10-01T10:05:00Z',
    ...overrides,
  }
}

const activeWrappers: VueWrapper[] = []

async function mountH3(patientId = 'RM-0010') {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'beranda', component: { template: '<div>Beranda</div>' } },
      { path: '/pemeriksaan', name: 'pilih-pasien', component: { template: '<div>Pilih Pasien</div>' } },
      { path: '/pemeriksaan/:patientId/unggah', name: 'unggah-foto', component: UnggahFotoView },
      { path: '/kunjungan/:visitId', name: 'hasil-kunjungan', component: { template: '<div>Hasil</div>' } },
      { path: '/pasien/:patientId', name: 'riwayat-pasien', component: { template: '<div>Riwayat</div>' } },
    ],
  })
  await router.push(`/pemeriksaan/${patientId}/unggah`)
  await router.isReady()

  const wrapper = mount(UnggahFotoView, {
    global: { plugins: [router] },
  })
  activeWrappers.push(wrapper)
  await flushPromises()
  return { wrapper, router }
}

describe('UnggahFotoView (H3)', () => {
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
    vi.stubGlobal('URL', {
      createObjectURL: vi.fn(() => 'blob:mock-preview'),
      revokeObjectURL: vi.fn(),
    })

    mocks.checkServerHealth.mockResolvedValue({
      status: 'ok',
      mode: 'cpu',
      label: 'CPU',
      short_label: 'CPU',
    })
    mocks.fetchPatient.mockResolvedValue({ ...SAMPLE_PATIENT })
    mocks.fetchPatientVisits.mockResolvedValue([
      makeVisit({ id: 1, visit_index: 1, visit_date: '2026-10-01' }),
      makeVisit({ id: 2, visit_index: 2, visit_date: '2026-10-17' }),
    ])
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    while (activeWrappers.length > 0) {
      activeWrappers.pop()?.unmount()
    }
  })

  it('menampilkan latar kerja bersih tanpa dekorasi latar, identitas pasien, dan tombol analisis nonaktif', async () => {
    const { wrapper } = await mountH3()

    expect(wrapper.find('#back-link').attributes('href')).toBe('/pemeriksaan')
    expect(wrapper.find('.h3-bg-decor').exists()).toBe(false)

    expect(wrapper.find('.patient .p-rm').text()).toBe('RM-0010')
    expect(wrapper.find('#badge').text()).toBe('Kunjungan ke-3')
    expect((wrapper.find('#run').element as HTMLButtonElement).disabled).toBe(true)
  })

  it('memilih foto mengaktifkan preview, GhostOverlay, toggle #gsw, dan tombol #run setelah konfirmasi', async () => {
    const { wrapper } = await mountH3()

    const fileInput = wrapper.find('#file')
    const mockFile = new File(['mock-bytes'], 'luka-kaki.jpg', { type: 'image/jpeg' })
    Object.defineProperty(fileInput.element, 'files', { value: [mockFile] })
    await fileInput.trigger('change')
    await flushPromises()

    expect(wrapper.find('.h3-bg-decor').exists()).toBe(false)
    expect(wrapper.find('#preview').exists()).toBe(true)
    expect(wrapper.find('#fname').text()).toBe('luka-kaki.jpg')

    await wrapper.find('#gsw').trigger('click')
    await flushPromises()
    expect(wrapper.find('#ghost').exists()).toBe(true)

    await wrapper.find('#chk').setValue(true)
    await flushPromises()
    expect((wrapper.find('#run').element as HTMLButtonElement).disabled).toBe(false)
  })

  it('menampilkan banner draf saat ada draf serta status kunjungan pertama untuk pasien baru', async () => {
    mocks.fetchPatientVisits.mockResolvedValueOnce([
      makeVisit({ id: 9, status: 'draft', visit_index: null, visit_date: '2026-10-18' }),
    ])
    const { wrapper: draftWrapper } = await mountH3()
    expect(draftWrapper.find('#draft-warning').exists()).toBe(true)
    expect(draftWrapper.find('#btn-resume-draft').exists()).toBe(true)

    mocks.fetchPatient.mockResolvedValueOnce({
      ...SAMPLE_PATIENT,
      id: 'RM-0099',
      n: 0,
      status: 'belum_ada',
    })
    mocks.fetchPatientVisits.mockResolvedValueOnce([])
    const { wrapper: firstWrapper } = await mountH3('RM-0099')
    expect(firstWrapper.find('#badge').text()).toBe('Kunjungan pertama')
    expect(firstWrapper.find('.baseline-note').exists()).toBe(true)
    expect(firstWrapper.find('#guide').attributes('open')).toBeDefined()
  })
})
