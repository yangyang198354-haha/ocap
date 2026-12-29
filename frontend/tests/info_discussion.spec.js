import { onTestFinished, beforeEach, afterEach, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createRouter, createMemoryHistory } from 'vue-router'
import InfoDiscussion from '@/portal/parts/InfoDiscussion.vue'
import { infoApi } from '@/shared/api'

vi.mock('@/shared/api', () => ({ infoApi: { read: vi.fn(), comments: vi.fn(), comment: vi.fn(), like: vi.fn(), likeComment: vi.fn() } }))
const stats = { read_count: 8, like_count: 2, comment_count: 3, liked: false }
const root = { id: 11, author: { id: 1, name: '邻居甲' }, body: '支持😊\n<script>alert(1)</script>',
  created_at: '2026-12-01T10:00:00+08:00', reply_to: null, root_id: null, parent_id: null, like_count: 0, liked: false, reply_count: 2 }
const child = { ...root, id: 12, author: { id: 2, name: '邻居乙' }, body: '回复甲', root_id: 11, parent_id: 11, reply_to: root.author, reply_count: 0 }
const button = (wrapper, text) => wrapper.findAll('button').find(row => row.text() === text)
let wrapper

beforeEach(() => {
  vi.resetAllMocks()
  infoApi.read.mockResolvedValue({ ...stats })
  infoApi.comments.mockImplementation((id, params) => Promise.resolve({ count: params.thread_id ? 2 : 1, results: structuredClone(params.thread_id ? [child] : [root]) }))
})
afterEach(() => { wrapper?.unmount(); document.body.innerHTML = '' })
async function open() {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/users/:id/profile', component: { template: '<div />' } }, { path: '/', component: { template: '<div />' } }] })
  await router.push('/')
  wrapper = mount(InfoDiscussion, { props: { postId: '5' }, global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()
}

it('显示去重阅读数、独立点赞状态及安全的作者和纯文本留言', async () => {
  await open()
  expect(infoApi.read).toHaveBeenCalledTimes(1)
  expect(wrapper.text()).toContain('阅读 8')
  expect(wrapper.get('.info-comment-author').attributes('href')).toBe('/users/1/profile')
  expect(wrapper.get('.info-comment-text').text()).toContain('<script>alert(1)</script>')
  expect(wrapper.find('script').exists()).toBe(false)
  infoApi.like.mockResolvedValue({ ...stats, like_count: 3, liked: true })
  await wrapper.get('.info-post-like').trigger('click'); await flushPromises()
  expect(infoApi.like).toHaveBeenCalledWith('5', true)
  expect(wrapper.get('.info-post-like').attributes('aria-pressed')).toBe('true')
  infoApi.like.mockResolvedValue(stats)
  await wrapper.get('.info-post-like').trigger('click'); await flushPromises()
  expect(infoApi.like).toHaveBeenLastCalledWith('5', false)
})

it('关闭互动时隐藏整个面板，不请求留言', async () => {
  infoApi.read.mockResolvedValue({ read_count: 8, interaction_enabled: false })
  await open()
  expect(wrapper.text()).toBe('')
  expect(wrapper.find('.info-discussion').exists()).toBe(false)
  expect(infoApi.read).toHaveBeenCalledTimes(1)
  expect(infoApi.comments).not.toHaveBeenCalled()
})

it('加载回复后可以继续回复并点赞，显示被回复者，发送后刷新线程', async () => {
  await open()
  await button(wrapper, '查看回复（2）').trigger('click'); await flushPromises()
  expect(infoApi.comments).toHaveBeenCalledWith('5', { thread_id: 11, page: 1, page_size: 20 })
  expect(wrapper.get('.info-replies').text()).toContain('邻居乙回复邻居甲')
  const replyRow = wrapper.get('.info-replies .info-comment')
  infoApi.likeComment.mockResolvedValue({ ...child, liked: true, like_count: 1 })
  await button(replyRow, '点赞 0').trigger('click'); await flushPromises()
  expect(infoApi.likeComment).toHaveBeenCalledWith('5', 12, true)
  await button(replyRow, '回复').trigger('click')
  expect(wrapper.get('.info-reply-target').text()).toContain('邻居乙')
  await wrapper.get('textarea').setValue('谢谢👍')
  infoApi.comment.mockResolvedValue({ comment: { ...child, id: 13 }, engagement: { ...stats, comment_count: 4 } })
  await wrapper.get('form').trigger('submit'); await flushPromises()
  expect(infoApi.comment).toHaveBeenCalledWith('5', '谢谢👍', 12)
  expect(wrapper.get('textarea').element.value).toBe('')
  expect(wrapper.text()).toContain('回复已发表')
})

it('表情插入光标处，发表失败保留输入；成功后清空并更新数量', async () => {
  await open()
  await wrapper.get('textarea').setValue('你好')
  wrapper.get('textarea').element.setSelectionRange(1, 1)
  await button(wrapper, '☺ 表情').trigger('click')
  await wrapper.get('[aria-label="插入表情 😊"]').trigger('click')
  expect(wrapper.get('textarea').element.value).toBe('你😊好')
  infoApi.comment.mockRejectedValueOnce(new Error('网络不稳定'))
  await wrapper.get('form').trigger('submit'); await flushPromises()
  expect(wrapper.get('textarea').element.value).toBe('你😊好')
  expect(wrapper.get('[role="alert"]').text()).toContain('网络不稳定')
  infoApi.comment.mockResolvedValue({ comment: root, engagement: { ...stats, comment_count: 4 } })
  await wrapper.get('form').trigger('submit'); await flushPromises()
  expect(infoApi.comment).toHaveBeenLastCalledWith('5', '你😊好', null)
  expect(wrapper.get('textarea').element.value).toBe('')
  expect(wrapper.text()).toContain('留言与回复 4')
})

it('加载失败可重试，不显示虚假的零数量；空白输入不能发送', async () => {
  infoApi.read.mockRejectedValueOnce(new Error('统计暂不可用'))
  infoApi.comments.mockRejectedValueOnce(new Error('留言暂不可用'))
  await open()
  expect(wrapper.text()).not.toContain('阅读 0')
  expect(wrapper.findAll('[role="alert"]')).toHaveLength(2)
  await wrapper.get('textarea').setValue(' \n ')
  await wrapper.get('form').trigger('submit')
  expect(infoApi.comment).not.toHaveBeenCalled()
  await button(wrapper, '重试').trigger('click'); await flushPromises()
  expect(wrapper.text()).toContain('阅读 8')
})

it('手机端按需打开编辑器，收起保留回复，失败可重试，成功关闭', async () => {
  const proto = HTMLDialogElement.prototype
  const { showModal, close } = proto
  onTestFinished(() => { Object.assign(proto, { showModal, close }) })
  proto.showModal = vi.fn()
  proto.close = vi.fn()
  await open()
  await wrapper.setProps({ mobile:true })
  expect(wrapper.find('textarea').exists()).toBe(false)
  await wrapper.get('.info-comment-actions button').trigger('click')
  await wrapper.get('textarea').setValue('谢谢分享')
  await wrapper.get('dialog header button').trigger('click')
  await wrapper.get('.compose').trigger('click')
  expect(wrapper.get('textarea').element.value).toBe('谢谢分享')
  infoApi.comment.mockRejectedValueOnce(new Error('网络异常')).mockResolvedValueOnce({ engagement:stats })
  await wrapper.get('form').trigger('submit')
  await flushPromises()
  expect(wrapper.get('dialog').text()).toContain('网络异常')
  await wrapper.get('form').trigger('submit')
  await flushPromises()
  expect(infoApi.comment).toHaveBeenLastCalledWith('5','谢谢分享',11)
  expect(wrapper.find('dialog').exists()).toBe(false)
  expect(wrapper.text()).toContain('回复已发表')
})
