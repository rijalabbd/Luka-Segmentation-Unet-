import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const mocks = vi.hoisted(() => ({
  checkServerHealth: vi.fn(),
  fetchPatients: vi.fn(),
}))

vi.mock('@/api/patients', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/api/patients')>()
  return {
    ...actual,
    checkServerHealth: mocks.checkServerHealth,
    fetchPatients: mocks.fetchPatients,
  }
})

import AppNavbar from '@/components/AppNavbar.vue'
import { clearClinicalContext, setClinicalContext } from '@/composables/useClinicalContext'
import { resetServerHealthForTest } from '@/composables/useServerHealth'
import type { PatientSummary } from '@/types/patient'

const FORBIDDEN_NAV_JARGON =
  /\b(PAC|pp|Baseline|baseline|LIFO|Last-In First-Out|Basis Relatif|Terkalibrasi|Titik Acuan|Terkunci|segmentasi|masker|longitudinal|backend|HTTP)\b|A₀|ΔA/i

const SAMPLE_PATIENTS: PatientSummary[] = [
  {
    id: 'RM-0001',
    nama: 'Tn. S',
    umur: 48,
    jk: 'Laki-laki',
    lokasi: 'Telapak kaki kanan',
    n: 4,
    terakhir: '2026-11-20',
    status: 'menurun',
    trend_status: 'menurun',
    is_demo: false,
  },
  {
    id: 'RM-0002',
    nama: 'Ny. L',
    umur: 55,
    jk: 'Perempuan',
    lokasi: 'Tungkai bawah kiri',
    n: 3,
    terakhir: '2026-11-18',
    status: 'stabil',
    trend_status: 'stabil',
    is_demo: false,
  },
]

const wrappers: VueWrapper[] = []

async function mountNavbar(initialPath = '/') {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'beranda', component: { template: '<div>Beranda</div>' } },
      { path: '/pemeriksaan', name: 'pilih-pasien', component: { template: '<div>Pasien</div>' } },
      { path: '/pemeriksaan/:patientId/unggah', name: 'unggah-foto', component: { template: '<div>Unggah</div>' } },
      { path: '/kunjungan/:visitId', name: 'hasil-kunjungan', component: { template: '<div>Hasil</div>' } },
      { path: '/pasien/:patientId', name: 'riwayat-pasien', component: { template: '<div>Riwayat</div>' } },
      { path: '/:pathMatch(.*)*', name: 'not-found', component: { template: '<div>404</div>' } },
    ],
  })

  await router.push(initialPath)
  await router.isReady()

  const wrapper = mount(AppNavbar, {
    global: { plugins: [router] },
  })
  wrappers.push(wrapper)
  await flushPromises()
  return { wrapper, router }
}

describe('AppNavbar (Adaptive Shell Opsi C)', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    resetServerHealthForTest()
    clearClinicalContext()
    mocks.checkServerHealth.mockResolvedValue({
      status: 'ok',
      mode: 'cpu',
      label: 'Model lokal siap dipakai (CPU)',
      short_label: 'CPU',
    })
    mocks.fetchPatients.mockResolvedValue([...SAMPLE_PATIENTS])
  })

  afterEach(() => {
    while (wrappers.length > 0) {
      wrappers.pop()?.unmount()
    }
  })

  it('mode floating pill matte di H1 Beranda (/) tanpa CTA duplikat dan tanpa context strip', async () => {
    const { wrapper } = await mountNavbar('/')

    const shell = wrapper.find('.nav-shell')
    expect(shell.classes()).toContain('is-floating')
    expect(shell.classes()).not.toContain('is-docked')

    const navLinks = wrapper.findAll('.topnav a')
    expect(navLinks.map((a) => a.text())).toEqual(['Beranda', 'Pemeriksaan'])
    expect(navLinks[0]?.attributes('aria-current')).toBe('page')
    expect(navLinks[1]?.attributes('aria-current')).toBeUndefined()

    expect(wrapper.find('.nav-cta').exists()).toBe(false)
    expect(wrapper.find('.nav-brand-dot').exists()).toBe(false)
    expect(wrapper.find('.nav-context-strip').exists()).toBe(false)
    expect(wrapper.find('.server-pill').text()).toContain('Server terhubung')
    expect(wrapper.text()).not.toMatch(FORBIDDEN_NAV_JARGON)
  })

  it('bertransformasi menjadi docked clinical bar + stepper aktif sesuai halaman kerja H2-H5', async () => {
    const { wrapper, router } = await mountNavbar('/pemeriksaan')

    expect(wrapper.find('.nav-shell').classes()).toContain('is-docked')
    expect(wrapper.find('.nav-accent-line').exists()).toBe(false)
    expect(wrapper.find('.nav-cta').exists()).toBe(false)
    expect(wrapper.find('.nav-context-strip').exists()).toBe(true)

    let activeStep = wrapper.find('.nav-step.is-active')
    expect(activeStep.text()).toContain('Pilih Pasien')

    await router.push('/pemeriksaan/RM-0001/unggah')
    await flushPromises()
    setClinicalContext({ patientId: 'RM-0001', patientName: 'Tn. S', location: 'Telapak kaki kanan' })
    await flushPromises()

    activeStep = wrapper.find('.nav-step.is-active')
    expect(activeStep.text()).toContain('Foto Luka')
    expect(wrapper.find('.nav-patient-chip').text()).toContain('RM-0001')
    expect(wrapper.find('.nav-patient-chip').text()).toContain('Tn. S')
    expect(wrapper.find('.nav-quick-link').attributes('href')).toBe('/pasien/RM-0001')

    await router.push('/kunjungan/15')
    await flushPromises()
    setClinicalContext({ patientId: 'RM-0001', patientName: 'Tn. S', visitIndex: 4, visitStatus: 'final' })
    await flushPromises()

    activeStep = wrapper.find('.nav-step.is-active')
    expect(activeStep.text()).toContain('Hasil & Riwayat')
    expect(wrapper.find('.nav-patient-visit').text()).toBe('Kunjungan ke-4')
    expect(wrapper.text()).not.toMatch(FORBIDDEN_NAV_JARGON)

    await router.push('/pasien/RM-0001')
    await flushPromises()
    expect(wrapper.find('.nav-quick-link').attributes('href')).toBe('/pemeriksaan/RM-0001/unggah')
    expect(wrapper.find('.nav-quick-link').text()).toBe('+ Foto Baru')
  })

  it('menampilkan status offline dan mendukung refresh di popover status server', async () => {
    mocks.checkServerHealth.mockRejectedValueOnce(new Error('offline'))
    const { wrapper } = await mountNavbar('/')

    expect(wrapper.find('.server-pill.offline').exists()).toBe(true)
    expect(wrapper.find('.server-pill').text()).toContain('Server tidak terhubung')

    await wrapper.find('.server-pill').trigger('click')
    await flushPromises()
    expect(wrapper.find('.server-popover').exists()).toBe(true)

    mocks.checkServerHealth.mockResolvedValueOnce({
      status: 'ok',
      mode: 'cpu',
      label: 'Layanan siap',
      short_label: 'CPU',
    })
    await wrapper.find('.server-refresh-btn').trigger('click')
    await flushPromises()
    expect(wrapper.find('.server-pill.online').exists()).toBe(true)
    expect(wrapper.find('.server-pill').text()).toContain('Server terhubung')
  })

  it('quick search (Ctrl+K / klik tombol) memuat pasien, memfilter, dan bernavigasi ke riwayat', async () => {
    const { wrapper, router } = await mountNavbar('/')

    await wrapper.find('#nav-quick-search-btn').trigger('click')
    await flushPromises()

    expect(wrapper.find('.qsearch-dialog').exists()).toBe(true)
    expect(wrapper.findAll('.qsearch-item')).toHaveLength(2)

    await wrapper.find('.qsearch-input').setValue('Ny. L')
    await flushPromises()
    const items = wrapper.findAll('.qsearch-item')
    expect(items).toHaveLength(1)
    expect(items[0]?.text()).toContain('RM-0002')

    await items[0]!.find('.qsearch-action-btn').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/pasien/RM-0002')
    expect(wrapper.find('.qsearch-dialog').exists()).toBe(false)
  })

  it('quick search memuat ulang daftar pasien saat dibuka kembali agar pasien baru langsung muncul', async () => {
    const { wrapper } = await mountNavbar('/pemeriksaan')

    await wrapper.find('#nav-quick-search-btn').trigger('click')
    await flushPromises()
    expect(wrapper.findAll('.qsearch-item')).toHaveLength(2)

    await wrapper.find('.qsearch-close').trigger('click')
    await flushPromises()

    mocks.fetchPatients.mockResolvedValueOnce([
      ...SAMPLE_PATIENTS,
      {
        id: 'RM-9999',
        nama: 'Tn. Baru',
        umur: 40,
        jk: 'Laki-laki',
        lokasi: 'Punggung kaki kanan',
        n: 0,
        terakhir: 'Belum ada kunjungan',
        status: 'belum_ada',
        trend_status: 'belum_ada',
        is_demo: false,
      },
    ])

    await wrapper.find('#nav-quick-search-btn').trigger('click')
    await flushPromises()
    expect(wrapper.findAll('.qsearch-item')).toHaveLength(3)
    expect(wrapper.text()).toContain('RM-9999')
  })
})
