import { expect, it } from 'vitest'
import { nextTick } from 'vue'
import { mountPage } from './helpers'
import { useThemeStore } from '@/theme/store'
import BusinessBanner from '@/portal/parts/BusinessBanner.vue'

it('三主题按业务切换插画和场景，插画始终排在文案前', async () => {
  const { wrapper, pinia } = await mountPage(BusinessBanner, {
    props: { name: 'wallet', label: '备用金', description: '待核销' }
  })
  const theme = useThemeStore(pinia)
  for (const key of ['neon', 'bento', 'terminal']) {
    theme._apply(key)
    await nextTick()
    for (const name of ['wallet', 'upload', 'income', 'bank', 'survey', 'vote']) {
      await wrapper.setProps({ name })
      const poll = ['survey', 'vote'].includes(name)
      expect(wrapper.get('.scene').attributes('src')).toContain(`/${poll ? 'profile' : 'me'}/${key}.jpg`)
      expect(wrapper.get('.business-art').attributes('src')).toContain(`/${key}-${name}.svg`)
      expect(wrapper.find(`.business-art + .copy ${poll ? 'h1' : 'h2'}`).exists()).toBe(true)
    }
  }
  wrapper.unmount()
})
