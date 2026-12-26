import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { describe, expect, it } from 'vitest'
import NotFoundView from '@/views/NotFoundView.vue'

describe('NotFoundView (404 catch-all)', () => {
  it('merender halaman 404 yang ramah beserta tautan pemulihan saat rute tidak dikenal', async () => {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/', name: 'beranda', component: { template: '<div>Beranda</div>' } },
        { path: '/pemeriksaan', name: 'pilih-pasien', component: { template: '<div>Pilih Pasien</div>' } },
        { path: '/:pathMatch(.*)*', name: 'not-found', component: NotFoundView },
      ],
    })
    await router.push('/rute-tidak-dikenal')
    await router.isReady()

    const wrapper = mount(NotFoundView, {
      global: { plugins: [router] },
    })
    await flushPromises()

    expect(wrapper.find('h1').text()).toBe('Halaman tidak ditemukan')
    expect(wrapper.find('#nf-home').attributes('href')).toBe('/')
    expect(wrapper.find('#nf-patients').attributes('href')).toBe('/pemeriksaan')
    wrapper.unmount()
  })
})
