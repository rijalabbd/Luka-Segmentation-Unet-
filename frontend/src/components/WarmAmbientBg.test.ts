import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import WarmAmbientBg from '@/components/WarmAmbientBg.vue'

describe('WarmAmbientBg', () => {
  it('merender kabut hangat dan kontur sudut minimal pada mode workspace (H2-H5)', () => {
    const wrapper = mount(WarmAmbientBg, {
      props: { variant: 'workspace' },
    })

    const root = wrapper.find('.warm-ambient-bg')
    expect(root.exists()).toBe(true)
    expect(root.attributes('aria-hidden')).toBe('true')
    expect(root.classes()).toContain('is-workspace')

    expect(wrapper.find('.warm-mist-sand').exists()).toBe(true)
    expect(wrapper.find('.warm-mist-sage').exists()).toBe(true)
    expect(wrapper.find('.warm-mist-ochre').exists()).toBe(false)
    expect(wrapper.find('.warm-contour-top').exists()).toBe(true)
    expect(wrapper.find('.warm-contour-bottom').exists()).toBe(true)
    expect(wrapper.findAll('.warm-flow-dash')).toHaveLength(2)
  })

  it('merender kabut hangat tambahan tanpa menggandakan kontur sudut pada mode hero (H1)', () => {
    const wrapper = mount(WarmAmbientBg, {
      props: { variant: 'hero' },
    })

    const root = wrapper.find('.warm-ambient-bg')
    expect(root.attributes('aria-hidden')).toBe('true')
    expect(root.classes()).toContain('is-hero')

    expect(wrapper.find('.warm-mist-sand').exists()).toBe(true)
    expect(wrapper.find('.warm-mist-sage').exists()).toBe(true)
    expect(wrapper.find('.warm-mist-ochre').exists()).toBe(true)
    expect(wrapper.find('.warm-contour-top').exists()).toBe(false)
    expect(wrapper.find('.warm-contour-bottom').exists()).toBe(false)
  })
})
