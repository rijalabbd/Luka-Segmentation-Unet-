import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const mocks = vi.hoisted(() => ({
  checkServerHealth: vi.fn(),
}))

vi.mock('@/api/patients', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/api/patients')>()
  return {
    ...actual,
    checkServerHealth: mocks.checkServerHealth,
  }
})

import { TREN_LABELS } from '@/lib/trenLabels'
import { formatComparisonArea } from '@/utils/visitWarnings'
import BerandaView from '@/views/BerandaView.vue'

const FORBIDDEN_TERMS =
  /\b(citra|tenaga medis|non-kontak|segmentasi|luas relatif|PAC|U-Net|ResNet(?:-34)?|Tren Menurun|A0|At)\b|A₀|Aₜ|ΔA/i

const activeWrappers: VueWrapper[] = []

async function mountH1() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'beranda', component: BerandaView },
      { path: '/pemeriksaan', name: 'pilih-pasien', component: { template: '<div>Pasien</div>' } },
    ],
  })
  await router.push('/')
  await router.isReady()

  const wrapper = mount(BerandaView, {
    global: { plugins: [router] },
  })
  activeWrappers.push(wrapper)
  await flushPromises()
  return { wrapper, router }
}

describe('BerandaView (H1)', () => {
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

  it('(a) memiliki tepat satu h1, tidak menduplikasi navbar, dan CTA menuju /pemeriksaan', async () => {
    const { wrapper } = await mountH1()

    const headings = wrapper.findAll('h1')
    expect(headings).toHaveLength(1)
    expect(headings[0]?.text()).toBe('Pantau perubahan luka dari kunjungan ke kunjungan.')
    expect(wrapper.find('header.topbar').exists()).toBe(false)

    const ctaLinks = wrapper
      .findAll('main a.btn')
      .map((a) => ({ text: a.text(), href: a.attributes('href') }))
    expect(ctaLinks).toEqual([
      { text: 'Mulai pemeriksaan →', href: '/pemeriksaan' },
      { text: 'Mulai pemeriksaan', href: '/pemeriksaan' },
    ])
  })

  it('(b) seluruh teks termasuk 4 slide HeroFlow bebas istilah terlarang dan disclaimer diagnosis tetap terbatasi', async () => {
    const { wrapper } = await mountH1()
    const stepButtons = wrapper.findAll('.hf-step-btn')
    expect(stepButtons).toHaveLength(4)

    for (const btn of stepButtons) {
      await btn.trigger('click')
      await flushPromises()
      const text = wrapper.text()
      expect(text).not.toMatch(FORBIDDEN_TERMS)
      const diagnosisMatches = text.match(/diagnosis/gi) ?? []
      expect(diagnosisMatches).toHaveLength(2)
    }

    expect(wrapper.find('.hero-note').text()).toContain('bukan diagnosis')
    expect(wrapper.find('#batasan').text()).toContain('Bukan alat diagnosis')
    expect(wrapper.find('.site-footer').text()).toBe('WoundAI · Pemantauan ulkus kusta')
  })

  it('(c & d) HeroFlow interaktif: berpindah 4 slide, memakai TREN_LABELS, format H4/H5, dan tombol Jeda/Putar', async () => {
    const { wrapper } = await mountH1()

    const card = wrapper.find('.hf-card')
    expect(card.exists()).toBe(true)
    expect(card.find('.hf-num').text()).toBe('01')
    expect(card.find('.hf-slide-title').text()).toBe('Foto luka')

    const stepButtons = wrapper.findAll('.hf-step-btn')

    await stepButtons[2]?.trigger('click')
    await flushPromises()
    expect(card.find('.hf-num').text()).toBe('03')
    expect(card.text()).toContain(TREN_LABELS.menurun)
    expect(card.text()).toContain('Luka mengecil 30% sejak kunjungan pertama')
    const barValues = card.findAll('.bar-val').map((el) => el.text())
    expect(barValues).toEqual([
      formatComparisonArea(5.0, '%'),
      formatComparisonArea(3.5, '%'),
    ])

    await stepButtons[3]?.trigger('click')
    await flushPromises()
    expect(card.find('.hf-num').text()).toBe('04')
    expect(card.text()).toContain('Catatan tenaga kesehatan')
    expect(card.text()).toContain('Penjelasan untuk pasien')

    const toggle = wrapper.find('.hf-toggle')
    expect(toggle.attributes('aria-pressed')).toBe('false')
    expect(toggle.text()).toContain('Jeda')
    await toggle.trigger('click')
    await flushPromises()
    expect(toggle.attributes('aria-pressed')).toBe('true')
    expect(toggle.text()).toContain('Putar')

    expect(wrapper.find('.hf-caption').text()).toBe('Contoh tampilan · bukan data pasien')
  })

  it('memiliki latar geometris Kemenkes dinamis, floating chip, dan dock di luar .hf-card', async () => {
    const { wrapper } = await mountH1()

    const stageWrap = wrapper.find('.hero-stage-wrap')
    expect(stageWrap.exists()).toBe(true)
    expect(stageWrap.classes()).toContain('is-slide-0')
    expect(wrapper.find('.hero-telemetry-svg').exists()).toBe(true)
    expect(stageWrap.findAll('.hero-orb')).toHaveLength(2)
    expect(stageWrap.find('.h1-gel-cell-svg').exists()).toBe(true)
    expect(stageWrap.find('.h1-lens-cluster-svg').exists()).toBe(true)
    expect(stageWrap.findAll('.hero-shape')).toHaveLength(3)
    expect(stageWrap.find('.hero-shape-pill').exists()).toBe(true)
    expect(stageWrap.find('.hero-shape-plus').exists()).toBe(true)
    expect(stageWrap.find('.hero-shape-arc').exists()).toBe(true)

    const guideShapes = wrapper.findAll('.guide-shape')
    expect(guideShapes).toHaveLength(2)
    expect(guideShapes.every((el) => el.attributes('aria-hidden') === 'true')).toBe(true)

    const card = wrapper.find('.hf-card')
    const dock = wrapper.find('.hf-dock')
    const chip = wrapper.find('.hf-float-chip')
    expect(card.exists()).toBe(true)
    expect(dock.exists()).toBe(true)
    expect(chip.exists()).toBe(true)
    expect(card.find('.hf-dock').exists()).toBe(false)
    expect(card.find('.hf-float-chip').exists()).toBe(false)
    expect(dock.findAll('.hf-step-btn')).toHaveLength(4)
    expect(chip.text()).toBe('Tahap 1/4 · Bayangan awal aktif')

    await dock.findAll('.hf-step-btn')[2]?.trigger('click')
    await flushPromises()
    expect(stageWrap.classes()).toContain('is-slide-2')
    expect(chip.text()).toBe('Tahap 3/4 · Terukur mengecil 30%')
  })

  it('(e) bagian privasi menyebut penyimpanan lokal serta pengiriman angka ke Gemini tanpa foto atau identitas', async () => {
    const { wrapper } = await mountH1()
    const privacyText = wrapper.find('#batasan').text()

    expect(privacyText).toContain('server lokal')
    expect(privacyText).toContain('Gemini')
    expect(privacyText).toContain('angka hasil ukur')
    expect(privacyText).toContain('bukan foto atau identitas')
    expect(privacyText).toContain('templat lokal')
  })
})
