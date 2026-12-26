import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { computed, ref } from 'vue'
import ElementPlus from 'element-plus'
import AdminFormDialog from '@/admin/components/AdminFormDialog.vue'
import AdminListPanel from '@/admin/components/AdminListPanel.vue'
import AdminStatusTag from '@/admin/components/AdminStatusTag.vue'
import { useAdminList } from '@/admin/components/useAdminList'

describe('管理端公共列表', () => {
  it('失败时保留筛选、隐藏过期结果，重试后恢复列表与分页', async () => {
    const panel = mount(AdminListPanel, {
      attachTo: document.body,
      props: { label: '申诉', loading: true },
      slots: { filters: '<input />', default: '记录', pagination: '分页' },
      global: { stubs: { ElButton: { template: '<button><slot /></button>' } } }
    })
    expect(panel.get('[role=status]').text()).toContain('正在加载')
    await panel.get('input').setValue('保留')
    await panel.setProps({ loading: false, error: '加载失败' })
    expect(panel.get('.list-results').isVisible()).toBe(false)
    await panel.get('[role=alert] button').trigger('click')
    expect(panel.emitted('retry')).toHaveLength(1)
    await panel.setProps({ error: '' })
    expect(panel.get('input').element.value).toBe('保留')
    expect(panel.get('.list-results').isVisible()).toBe(true)
    expect(panel.get('.list-results').text()).toContain('分页')
    panel.unmount()
  })

  it('翻页失败按原页重试，筛选及更改页大小回到首页', async () => {
    const filter = ref('PENDING')
    const fetch = vi.fn().mockRejectedValueOnce(new Error('请求失败')).mockResolvedValue({ count: 23, results: [1] })
    const list = useAdminList({ fetch, filters: computed(() => ({ status: filter.value })) })
    await list.gotoPage(2)
    expect(list.listError.value).toBeTruthy()
    await list.load()
    expect(fetch).toHaveBeenLastCalledWith({ status: 'PENDING', page: 2, page_size: 20 })
    expect(list.listError.value).toBe('')
    filter.value = 'APPROVED'
    await list.resetAndLoad()
    expect(fetch).toHaveBeenLastCalledWith({ status: 'APPROVED', page: 1, page_size: 20 })
    await list.gotoPage(2)
    await list.changePageSize(50)
    expect(fetch).toHaveBeenLastCalledWith({ status: 'APPROVED', page: 1, page_size: 50 })
  })

  it('较早的失败响应不覆盖最新结果', async () => {
    let reject
    const first = new Promise((_, fail) => { reject = fail })
    const list = useAdminList({ fetch: vi.fn().mockReturnValueOnce(first).mockResolvedValue([2]) })
    const previous = list.load()
    await list.gotoPage(2)
    reject(new Error('已过期'))
    await previous
    expect(list.listError.value).toBe('')
    expect(list.items.value).toEqual([2])
  })

  it('状态同时提供文字及语义颜色，默认中性', async () => {
    const tag = mount(AdminStatusTag, { slots: { default: '已关闭' } })
    expect(tag.classes()).toContain('neutral')
    expect(tag.text()).toBe('已关闭')
    await tag.setProps({ tone: 'warning' })
    expect(tag.classes()).toContain('warning')
  })
})

describe('管理端表单弹窗', () => {
  it('保存中禁用提交和关闭，失败后保留输入并允许重试', async () => {
    const dialog = mount(AdminFormDialog, {
      props: { modelValue: true, title: '新建管理员' },
      attachTo: document.body,
      slots: { default: '<input />' },
      global: { plugins: [ElementPlus] }
    })
    await vi.waitFor(() => expect(dialog.find('form').exists()).toBe(true))
    await dialog.get('input').setValue('test')
    await dialog.get('form').trigger('submit')
    await dialog.setProps({ saving: true })
    expect(dialog.find('.el-dialog__headerbtn').exists()).toBe(false)
    await dialog.get('form').trigger('submit')
    expect(dialog.emitted('submit')).toHaveLength(1)
    await dialog.setProps({ saving: false, error: '账号已存在' })
    expect(dialog.get('[role=alert]').text()).toBe('账号已存在')
    expect(dialog.get('input').element.value).toBe('test')
    await dialog.get('.el-button--primary').trigger('click')
    expect(dialog.emitted('submit')).toHaveLength(2)
    dialog.unmount()
  })
})
