import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const mocks = vi.hoisted(() => ({
  checkServerHealth: vi.fn(),
  fetchPatients: vi.fn(),
  fetchNextRmCode: vi.fn(),
  createPatient: vi.fn(),
}))

vi.mock('@/api/patients', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/api/patients')>()
  return {
    ...actual,
    checkServerHealth: mocks.checkServerHealth,
    fetchPatients: mocks.fetchPatients,
    fetchNextRmCode: mocks.fetchNextRmCode,
    createPatient: mocks.createPatient,
  }
})

import { formatPatientTrendBadge } from '@/lib/trenLabels'
import type { PatientSummary } from '@/types/patient'
import PilihPasienView from '@/views/PilihPasienView.vue'

const SAMPLE_PATIENTS: PatientSummary[] = [
  {
    id: 'RM-0012',
    nama: 'Tn. B',
    umur: 46,
    jk: 'Laki-laki',
    lokasi: 'Telapak kaki kanan',
    n: 3,
    terakhir: '2026-10-15',
    status: 'menurun',
    trend_status: 'menurun',
    is_demo: false,
  },
  {
    id: 'RM-0019',
    nama: 'Ny. S',
    umur: 52,
    jk: 'Perempuan',
    lokasi: 'Tungkai bawah kiri',
    n: 2,
    terakhir: '2026-10-12',
    status: 'stabil',
    trend_status: 'stabil',
    is_demo: false,
  },
]

const activeWrappers: VueWrapper[] = []

async function mountH2() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'beranda', component: { template: '<div>Beranda</div>' } },
      { path: '/pemeriksaan', name: 'pilih-pasien', component: PilihPasienView },
      {
        path: '/pemeriksaan/:patientId/unggah',
        name: 'unggah-foto',
        component: { template: '<div>Unggah</div>' },
      },
      {
        path: '/pasien/:patientId',
        name: 'riwayat-pasien',
        component: { template: '<div>Riwayat</div>' },
      },
    ],
  })
  await router.push('/pemeriksaan')
  await router.isReady()

  const wrapper = mount(PilihPasienView, {
    global: { plugins: [router] },
  })
  activeWrappers.push(wrapper)
  await flushPromises()
  return { wrapper, router }
}

describe('PilihPasienView (H2)', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    sessionStorage.clear()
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
    mocks.fetchPatients.mockResolvedValue([...SAMPLE_PATIENTS])
    mocks.fetchNextRmCode.mockResolvedValue('RM-0021')
    mocks.createPatient.mockImplementation(async (payload) => ({
      id: payload.id,
      nama: payload.nama ?? null,
      umur: payload.umur ?? null,
      jk: payload.jk ?? null,
      lokasi: payload.lokasi ?? null,
      n: 0,
      terakhir: '-',
      status: 'belum_ada',
      trend_status: 'belum_ada',
      is_demo: false,
    }))
  })

  afterEach(() => {
    while (activeWrappers.length > 0) {
      activeWrappers.pop()?.unmount()
    }
  })

  it('menampilkan latar kerja bersih tanpa dekorasi latar, judul, dan 2 tab pasien', async () => {
    const { wrapper } = await mountH2()

    expect(wrapper.find('.h2-bg-decor').exists()).toBe(false)

    expect(wrapper.find('h1').text()).toBe('Pilih Pasien')
    expect(wrapper.findAll('[role="tab"]').map((t) => t.text())).toEqual([
      'Pasien Lama',
      'Pasien Baru',
    ])

    await wrapper.find('#tab-baru').trigger('click')
    await flushPromises()
    expect(wrapper.find('#tab-baru').attributes('aria-selected')).toBe('true')

    await wrapper.find('#tab-lama').trigger('click')
    await flushPromises()
    expect(wrapper.find('#tab-lama').attributes('aria-selected')).toBe('true')
  })

  it('memuat daftar pasien dengan label tren, menyaring pencarian via #q, menghapus via #clear, dan tautan valid', async () => {
    const { wrapper } = await mountH2()

    const cards = wrapper.findAll('#list .card')
    expect(cards).toHaveLength(2)
    expect(cards[0]?.text()).toContain('RM-0012')
    expect(cards[0]?.find('.trend-bar.good').exists()).toBe(true)
    expect(cards[0]?.text()).toContain(formatPatientTrendBadge('menurun'))
    expect(cards[0]?.find('.card-history-btn').attributes('href')).toBe('/pasien/RM-0012')
    expect(cards[0]?.find('.card-primary-btn').attributes('href')).toBe(
      '/pemeriksaan/RM-0012/unggah',
    )

    const input = wrapper.find('#q')
    await input.setValue('RM-0019')
    await flushPromises()
    expect(wrapper.findAll('#list .card')).toHaveLength(1)
    expect(wrapper.find('#count').text()).toContain('1 dari 2 pasien')

    const clearBtn = wrapper.find('#clear')
    expect(clearBtn.classes()).toContain('show')
    await clearBtn.trigger('click')
    await flushPromises()
    expect(wrapper.findAll('#list .card')).toHaveLength(2)

    // Pencarian kode RM tanpa tanda hubung ("RM0012")
    await input.setValue('RM0012')
    await flushPromises()
    expect(wrapper.findAll('#list .card')).toHaveLength(1)
    expect(wrapper.find('#list .card .rm').text()).toBe('RM-0012')
    await clearBtn.trigger('click')
    await flushPromises()

    // Filter pil status tren
    await wrapper.find('#filter-stabil').trigger('click')
    await flushPromises()
    expect(wrapper.findAll('#list .card')).toHaveLength(1)
    expect(wrapper.find('#list .card .rm').text()).toBe('RM-0019')
    await wrapper.find('#filter-all').trigger('click')
    await flushPromises()
    expect(wrapper.findAll('#list .card')).toHaveLength(2)
  })

  it('berpindah ke Pasien Baru, memuat kode RM otomatis, memvalidasi persetujuan wajib, dan mengirim pendaftaran', async () => {
    const { wrapper, router } = await mountH2()

    await wrapper.find('#tab-baru').trigger('click')
    await flushPromises()

    expect(mocks.fetchNextRmCode).toHaveBeenCalledTimes(1)
    expect((wrapper.find('#rm').element as HTMLInputElement).value).toBe('RM-0021')

    await wrapper.find('#form').trigger('submit')
    await flushPromises()
    expect(wrapper.find('#consent-err').text()).toContain('Centang persetujuan dokumentasi foto')
    expect(mocks.createPatient).not.toHaveBeenCalled()

    await wrapper.find('#consent').setValue(true)
    await wrapper.find('#nama').setValue('Tn. K')
    await wrapper.find('#form').trigger('submit')
    await flushPromises()

    expect(mocks.createPatient).toHaveBeenCalledWith({
      id: 'RM-0021',
      nama: 'Tn. K',
      umur: null,
      jk: null,
      lokasi: null,
      consent: true,
    })
    expect(router.currentRoute.value.path).toBe('/pemeriksaan/RM-0021/unggah')
  })
})
