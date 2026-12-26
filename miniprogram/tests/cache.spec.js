import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { useAuthStore } from '../store/auth'
import { http, setToken } from '../utils/http'
import { newsWindow, article, pollDetail } from '../utils/contentCache'
import { acceptScope, homeModule, invalidate } from '../utils/sessionCache'
import { cachedImage, avatarFile } from '../utils/imageCache'
import { respondWith, requests } from './helpers'
import { runLifecycle, triggerPageHook } from './stubs/uni-app'
import Home from '../pages/index/index.vue'
import { createInfoFeed, newInfoFeedState } from '../../shared/info-feed.mjs'

beforeEach(() => setToken('alice'))
afterEach(() => {
  setToken('')
  vi.useRealTimers()
  vi.unstubAllGlobals()
  delete uni.getFileSystemManager
  delete uni.downloadFile
})

it('登录复用资料，回首页只校验一次，变更只取对应模块，下拉强刷', async () => {
  const sync = { permissions:'guest', profile:'me1', finance:'a', polls:'a', resolutions:'a', info:'a' }
  const me = { profile: { nickname: '居民' }, identities: { is_guest: true } }
  respondWith({
    'GET /me': params => ({ sync: { ...sync }, ...(params?.known ? {} : me) }),
    'GET /resolutions': { results: [] }, 'GET /polls': { results: [] },
    'GET /info/posts': { results: [], order: [], valid_for: 300 },
    'GET /ledger/accounts/summary': { accounts: [] }
  })
  const pinia = createPinia()
  const auth = useAuthStore(pinia)
  await auth.fetchMe('login')
  const wrapper = mount(Home, { global: { plugins: [pinia] } })
  await runLifecycle()
  const paths = () => requests().filter(r => r.path.startsWith('/')).map(r => r.path)
  expect(paths().filter(x => x === '/me')).toHaveLength(1)
  uni.request.mockClear()
  await wrapper.vm.load()
  expect(paths()).toEqual(['/me'])
  expect(requests()[0].data.known).toBe('me1')
  expect(auth.me.profile.nickname).toBe('居民')
  sync.polls = 'b'
  uni.request.mockClear()
  await wrapper.vm.load()
  expect(paths()).toEqual(['/me', '/polls'])
  uni.request.mockClear()
  await triggerPageHook('pullDownRefresh')
  expect(paths()).toEqual(expect.arrayContaining(['/me','/polls','/resolutions','/ledger/accounts/summary','/info/posts']))
  wrapper.unmount()
})

it('相同 GET 并发复用，写操作后失效，过期或权限变化不复用', async () => {
  respondWith({ 'GET /polls': {}, 'POST /change': {} })
  await Promise.all([http.get('/polls'), http.get('/polls')])
  expect(requests()).toHaveLength(1)
  vi.useFakeTimers()
  const load = vi.fn(async () => ({}))
  const read = () => homeModule('finance', { permissions: 'p', finance: '1' }, 30, load)
  acceptScope('p')
  await read(); await read()
  expect(load).toHaveBeenCalledTimes(1)
  await http.post('/change', {})
  await read()
  vi.advanceTimersByTime(31000)
  await read()
  acceptScope('new')
  await read()
  expect(load).toHaveBeenCalledTimes(4)
})

it('资讯按版本合并，删除下线项，签名到期后不发送旧版本，切号清空', async () => {
  vi.useFakeTimers()
  const a = { revision:'a', id:1 }, b = { revision:'b', id:2 }, c = { revision:'c', id:3 }
  const reply = (results, order) => respondWith({ 'GET /info/posts': { results, order, valid_for: 50 } })
  reply([a,b], ['a','b'])
  await newsWindow('home', {}, false, 'head1')
  invalidate()
  expect((await newsWindow('home', {}, false, 'head1')).results).toEqual([a,b])
  expect(requests()).toHaveLength(1)
  reply([c], ['c','a'])
  expect((await newsWindow('home', {}, false, 'head2')).results).toEqual([c,a])
  expect(requests().at(-1).data.known).toBe('a,b')
  vi.advanceTimersByTime(51000)
  reply([c,a], ['c','a'])
  await newsWindow('home', {}, false, 'head2')
  expect(requests().at(-1).data.known).toBeUndefined()
  setToken('bob')
  expect(uni.getStorageSync('ocap_sync_home')).toBeFalsy()
})

it('正文每次先确认发布状态，404 后删除缓存', async () => {
  const data = { id:4, title:'公告', revision:'v1', valid_for:300 }
  respondWith({ 'GET /info/posts/4': p => p.known ? { unchanged:true, revision:'v1' } : data })
  expect(await article(4)).toEqual(data)
  expect(await article(4)).toEqual(data)
  expect(requests().at(-1).data.known).toBe('v1')
  respondWith({})
  await expect(article(4)).rejects.toMatchObject({ status:404 })
  expect(uni.getStorageSync('ocap_sync_articles')).toEqual([])
})

it('结束投票只在内存中复用结果，切换账号不带旧版本', async () => {
  const detail = { id: 8, status: 'CLOSED', revision: 'done', my_response: [{ value: 'private' }] }
  respondWith({ 'GET /polls/8': p => p.known ? { unchanged: true, revision: 'done' } : detail })
  await pollDetail(8)
  expect(await pollDetail(8)).toEqual(detail)
  expect(requests().at(-1).data.known).toBe('done')
  setToken('bob')
  await pollDetail(8)
  expect(requests().at(-1).data.known).toBeUndefined()
})

it('列表首屏顺序变化后，下一页使用新的游标', async () => {
  const state = newInfoFeedState()
  const fetch = vi.fn().mockResolvedValueOnce({ results:[{id:1}], next_cursor:'old' })
    .mockResolvedValueOnce({ results:[{id:2}], next_cursor:'new' })
    .mockResolvedValueOnce({ results:[{id:2},{id:3}], next_cursor:null })
  const feed = createInfoFeed(state, fetch)
  await feed.loadMore()
  await feed.refreshHead()
  await feed.loadMore()
  expect(fetch.mock.calls[2][0].cursor).toBe('new')
  expect(state.items.map(i => i.id)).toEqual([2,3])
})

function disk() {
  vi.stubGlobal('wx', { env: { USER_DATA_PATH:'wxfile://usr' } })
  const files = new Set()
  const manager = {
    statSync: path => {
      if (path !== 'tmp.jpg' && !files.has(path)) throw new Error('not found')
      return { size: 20 * 1024 * 1024 }
    },
    copyFile: ({ destPath, success }) => { files.add(destPath); success() },
    unlinkSync: path => files.delete(path)
  }
  uni.getFileSystemManager = () => manager
  uni.downloadFile = vi.fn(({ success }) => success({ statusCode:200, tempFilePath:'tmp.jpg' }))
  return files
}

it('不同签名同一图片只下载一次，区分裁剪版本，50MB 淘汰及退出清理', async () => {
  const files = disk()
  const a = cachedImage('/a?sig=1', 'thumb:1')
  const b = cachedImage('/a?sig=2', 'thumb:1')
  expect(await a).toEqual(await b)
  expect(await cachedImage('/a?sig=3','thumb:1')).toEqual(await a)
  expect(uni.downloadFile).toHaveBeenCalledTimes(1)
  await cachedImage('/a?sig=4','thumb:2')
  await avatarFile('/api/v1/attachments/99/download')
  expect(uni.downloadFile).toHaveBeenCalledTimes(3)
  expect(uni.downloadFile.mock.calls[0][0].header).toEqual({})
  expect(uni.downloadFile.mock.calls[2][0].header.Authorization).toBe('Bearer alice')
  expect(files.size).toBe(2)
  setToken('')
  expect(files.size).toBe(0)
})

it('下载队列最多四个并发，切号后旧结果不落盘', async () => {
  const files = disk()
  const callbacks = []
  uni.downloadFile.mockImplementation(({ success }) => callbacks.push(success))
  const jobs = [1,2,3,4,5].map(k => cachedImage('/'+k, 'full:'+k))
  expect(callbacks).toHaveLength(4)
  setToken('bob')
  callbacks.forEach(done => done({ statusCode:200, tempFilePath:'tmp.jpg' }))
  expect(await Promise.all(jobs)).toEqual(['','','','',''])
  expect(files.size).toBe(0)
})

it('权限变化删除缓存文件，存储空间不足时使用下载临时文件', async () => {
  const files = disk()
  acceptScope('owner')
  await cachedImage('/a','full:1')
  expect(files.size).toBe(1)
  acceptScope('guest')
  expect(files.size).toBe(0)
  uni.getFileSystemManager().copyFile = ({ fail }) => fail()
  expect(await cachedImage('/b','full:2')).toBe('tmp.jpg')
})

it('下载失败重试一次，30 天到期自动重新下载', async () => {
  vi.useFakeTimers()
  disk()
  uni.downloadFile.mockImplementationOnce(({ fail }) => fail())
  await cachedImage('/a','full:3')
  expect(uni.downloadFile).toHaveBeenCalledTimes(2)
  vi.advanceTimersByTime(30 * 86400000)
  await cachedImage('/a','full:3')
  expect(uni.downloadFile).toHaveBeenCalledTimes(3)
})
