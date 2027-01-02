// ocap_batch_1118 GROUP_D：管理端清册表头排序（MOD-151）与席位页持有人/待绑定/冲突/提示（MOD-152）。
// 层级：unit（页面级：真实页面 + 真实 api.js，仅 mock HTTP 层与确认框）。TC-UNIT-1401 起。溯源：US-254/255/256/258/259。
import { beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'

const mocked = await vi.hoisted(async () => {
  const { createHttpMock } = await import('./http.mock.js')
  return createHttpMock()
})
vi.mock('@/shared/http', () => mocked)
const confirmMock = vi.hoisted(() => ({ confirmDanger: vi.fn() }))
vi.mock('@/shared/confirm', () => confirmMock)

import { mountPage, routeTable } from './helpers.js'
import AdminRegistry from '@/admin/AdminRegistry.vue'
import AdminSeats from '@/admin/AdminSeats.vue'

const { adminHttp } = mocked
const flush = async () => { await flushPromises(); await new Promise((r) => setTimeout(r, 0)); await flushPromises() }
const buttonOf = (wrapper, text) => wrapper.findAll('button').find((b) => b.text().includes(text))

beforeAll(() => {
  if (!global.ResizeObserver) global.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} }
})
beforeEach(() => {
  vi.clearAllMocks()
  confirmMock.confirmDanger.mockReset().mockResolvedValue(true)
  for (const m of Object.values(adminHttp)) m.mockReset()
  localStorage.clear()
  localStorage.setItem('ocap_admin_token', 'atok')
  document.body.innerHTML = ''
})

// ------------------------------------------------------------------ US-254 / US-255
describe('AdminRegistry：表头排序（US-254、US-255）', () => {
  const UNIT = (id, b, u, f, r) => ({ id, specific_part: `${b}${u}${f}${r}`, building: b, unit_no: u, floor: f, room: r, unit_type: 'RESIDENCE', unit_type_label: '住宅', area: '89.50', owners: [] })
  const mountRegistry = async () => {
    adminHttp.get.mockImplementation(routeTable({
      '/admin/registry/units': { count: 45, results: Array.from({ length: 20 }, (_, i) => UNIT(i + 1, '1栋', '1单元', '2', String(201 + i))) },
      '/admin/registry/units/filter-options': { buildings: ['1栋'], unit_nos: ['1单元'] }
    }))
    const { wrapper } = await mountPage(AdminRegistry)
    await buttonOf(wrapper, '逐列核对').trigger('click')
    await flush()
    return wrapper
  }
  const calls = () => adminHttp.get.mock.calls.filter((c) => c[0] === '/admin/registry/units')
  const last = () => calls().at(-1)[1].params
  const headerOf = (w, label) => w.findAll('th').find((th) => th.text().trim() === label)

  it('TC-UNIT-1401 / AC-254-01、AC-255-04：初次进入（未点击表头）请求不带 sort/order（服务端默认升序）；只有楼栋、单元、楼层、房号四个表头可排序，类型/面积/业主/专有部分/操作表头不可排序', async () => {
    const w = await mountRegistry()
    expect(last().sort).toBeUndefined()
    expect(last().order).toBeUndefined()
    const sortable = w.findAll('th.is-sortable').map((th) => th.text().trim())
    expect(sortable).toEqual(['楼栋', '单元', '楼层', '房号'])
    for (const label of ['专有部分', '类型', '面积', '业主', '操作']) {
      const th = headerOf(w, label)
      if (th) expect(th.classes(), label).not.toContain('is-sortable')
    }
  })

  it('TC-UNIT-1402 / AC-255-01：点击"楼层"表头 → 以楼层为主排序键升序请求（sort=floor&order=asc），再点 → 降序（order=desc），再点 → 切回升序；表头显示当前方向指示（ascending/descending 类）', async () => {
    const w = await mountRegistry()
    const clickFloor = async () => { await headerOf(w, '楼层').trigger('click'); await flush() }
    await clickFloor()
    expect([last().sort, last().order]).toEqual(['floor', 'asc'])
    expect(headerOf(w, '楼层').classes()).toContain('ascending')
    await clickFloor()
    expect([last().sort, last().order]).toEqual(['floor', 'desc'])
    expect(headerOf(w, '楼层').classes()).toContain('descending')
    await clickFloor()
    expect([last().sort, last().order]).toEqual(['floor', 'asc'])
  })

  it('TC-UNIT-1403 / AC-255-02、AC-255-03：房号降序后翻页与改过滤条件都保持排序（sort=room&order=desc 随请求带上，页码生效）；排序变化回到第 1 页', async () => {
    const w = await mountRegistry()
    w.findComponent({ name: 'ElTable' }).vm.$emit('sort-change', { prop: 'room', order: 'descending' })
    await flush()
    expect([last().sort, last().order, last().page]).toEqual(['room', 'desc', 1])
    w.findComponent({ name: 'ElPagination' }).vm.$emit('current-change', 2)
    await flush()
    expect([last().sort, last().order, last().page]).toEqual(['room', 'desc', 2])
    await w.find('input[placeholder="房号"]').setValue('9')
    await w.find('input[placeholder="房号"]').trigger('change')
    await flush()
    expect([last().sort, last().order, last().room, last().page]).toEqual(['room', 'desc', '9', 1])
  })

  it('TC-UNIT-1404 / AC-255-03：点击"重置"→ 清除过滤与排序（请求不再带 sort/order，即默认升序），表头指示清除', async () => {
    const w = await mountRegistry()
    w.findComponent({ name: 'ElTable' }).vm.$emit('sort-change', { prop: 'building', order: 'descending' })
    await flush()
    expect(last().sort).toBe('building')
    await buttonOf(w, '重置').trigger('click')
    await flush()
    expect(last().sort).toBeUndefined()
    expect(last().order).toBeUndefined()
    expect(w.findAll('th.ascending, th.descending')).toHaveLength(0)
  })

  it('TC-UNIT-1405 / IFC-361：sort-change 取消排序（order=null）→ 不带 sort/order；四列 prop 恰为后端白名单 building/unit_no/floor/room', async () => {
    const w = await mountRegistry()
    w.findComponent({ name: 'ElTable' }).vm.$emit('sort-change', { prop: 'unit_no', order: 'ascending' })
    await flush()
    expect([last().sort, last().order]).toEqual(['unit_no', 'asc'])
    w.findComponent({ name: 'ElTable' }).vm.$emit('sort-change', { prop: 'unit_no', order: null })
    await flush()
    expect(last().sort).toBeUndefined()
  })
})

// ------------------------------------------------------------------ US-256 / US-258 / US-259（席位页）
describe('AdminSeats：持有人、待绑定、冲突、提示（US-258、US-259）', () => {
  const BOUND = { id: 1, position: 'MEMBER', user: { id: 7, account_no: '1000000007', nickname: '昵称甲', phone: '13800000001' }, term_start: '2026-01-01', term_end: '2027-01-01', status: 'ACTIVE', effective: true, holder: { kind: 'USER', unit_text: null, owner_name: null }, bind_state: 'BOUND' }
  const PENDING = { id: 2, position: 'MEMBER', user: null, term_start: '2026-01-01', term_end: '2027-01-01', status: 'ACTIVE', effective: true, holder: { kind: 'REGISTRY_OWNER', unit_text: '1栋1单元9层902号', owner_name: '业主乙' }, bind_state: 'PENDING_BIND' }
  const CONFLICT = { ...PENDING, id: 3, holder: { kind: 'REGISTRY_OWNER', unit_text: '2栋1单元1层101号', owner_name: '业主丙' }, bind_state: 'CONFLICT' }
  const mountSeats = async (rows, config = {}) => {
    adminHttp.get.mockImplementation(routeTable({
      '/admin/committee/seats': { count: rows.length, results: rows }, '/admin/committee/config': { cap_member: 6, ...config }
    }))
    const { wrapper } = await mountPage(AdminSeats)
    await flush()
    return wrapper
  }

  it('TC-UNIT-1410 / AC-258-01/04：第 1 行显示昵称（#id），第 2 行显示"1栋1单元9层902号 · 业主乙"+"待绑定"，冲突行显示绑定冲突，管理端显示完整手机号', async () => {
    const w = await mountSeats([BOUND, PENDING, CONFLICT])
    const rows = w.findAll('tbody tr')
    expect(rows).toHaveLength(3)
    expect(rows[0].text()).toContain('昵称甲（#7）')
    expect(rows[0].text()).not.toContain('待绑定')
    expect(rows[1].text()).toContain('1栋1单元9层902号')
    expect(rows[1].text()).toContain('业主乙')
    expect(rows[1].text()).toContain('待绑定')
    expect(rows[2].text()).toContain('2栋1单元1层101号')
    expect(rows[2].text()).toContain('业主丙')
    expect(rows[2].text()).toContain('绑定冲突')
    expect(rows[0].text()).toContain('13800000001')
  })

  it('TC-UNIT-1411 / AC-258-02：待绑定席位与已绑定席位一样提供"变更为"与"撤销"，撤销确认框用清册业主姓名，成功后 DELETE /admin/committee/seats/{id}', async () => {
    const w = await mountSeats([PENDING])
    adminHttp.delete.mockResolvedValue({})
    const row = w.find('tbody tr')
    await buttonOf(row, '管理').trigger('click')
    await flush()
    expect(document.querySelector('.seat-record').textContent).toContain('变更职位')
    document.querySelector('.seat-record .revoke').click()
    await flush()
    expect(confirmMock.confirmDanger).toHaveBeenCalledWith('revokeSeat', expect.objectContaining({ name: expect.stringContaining('业主乙') }))
    expect(adminHttp.delete).toHaveBeenCalledWith('/admin/committee/seats/2', { data: { expected: { position:'MEMBER', bound_id:null } } })
  })

  it('TC-UNIT-1412 / Q-B18-33、AC-259：config.half_majority_hint 的 pending_bind>0 时显示未绑定人数和所需票数，can_pass=false 提示无法通过；仅提示不禁用任何按钮；pending_bind=0 不提示', async () => {
    let w = await mountSeats([PENDING], { half_majority_hint: { mode: 'ACTIVE', denominator: 4, pending_bind: 2, need_agree: 3, can_pass: false } })
    expect(w.find('.seat-hint').text()).toMatch(/2 人未绑定.*至少需 3 票同意/)
    expect(w.text()).toContain('当前半数以上同意决议无法通过')
    await w.find('.seat-hint button').trigger('click')
    expect(adminHttp.get).toHaveBeenCalledWith('/admin/committee/seats', { params:expect.objectContaining({ scope:'voting' }) })
    expect(w.findAll('button').filter((b) => b.attributes('disabled') !== undefined).map((b) => b.text())).not.toContain('登记任职信息')
    expect(buttonOf(w, '登记任职信息').attributes('disabled')).toBeUndefined()
    w.unmount()
    w = await mountSeats([PENDING], { half_majority_hint: { mode: 'ACTIVE', denominator: 6, pending_bind: 1, need_agree: 4, can_pass: true } })
    expect(w.text()).toContain('至少需 4 票同意')
    expect(w.text()).not.toContain('无法通过')
    w.unmount()
    w = await mountSeats([BOUND], { half_majority_hint: { mode: 'ACTIVE', denominator: 5, pending_bind: 0, need_agree: 3, can_pass: true } })
    expect(w.find('.seat-hint').exists()).toBe(false)
  })

  it('TC-UNIT-1413 / REQ-FUNC-291：昵称/姓名/电话/专有部分输入与楼栋/单元/职位一起作为筛选参数提交', async () => {
    const w = await mountSeats([BOUND])
    const input = (placeholder) => w.findAll('input').find((i) => i.attributes('placeholder') === placeholder)
    for (const [placeholder, value] of [['昵称', '昵称甲'], ['姓名', '业主乙'],
      ['电话', '13800001111'], ['专有部分', '903'], ['房号', '902']]) {
      await input(placeholder).setValue(value)
      await input(placeholder).trigger('change')
    }
    await flush()
    const call = adminHttp.get.mock.calls.filter((c) => c[0] === '/admin/committee/seats').at(-1)
    expect(call[1].params).toMatchObject({
      bucket: 'active', nickname: '昵称甲', name: '业主乙', phone: '13800001111',
      unit_keyword: '903', room: '902'
    })
  })

  it('只读历史记录保留完整电话、实际结束日期和独立分页，逐列核对展示 17 列', async () => {
    const record = { ...PENDING, status:'REVOKED', end_reason:'REVOKED', ended_at:'2027-01-08T09:10:00+08:00',
      holder_detail:{ phone:'13900000008' } }
    adminHttp.get.mockImplementation(routeTable({
      '/admin/committee/config': { cap_member:6, occupied:{ MEMBER:4 } },
      '/admin/registry/unit-options': { options:[] },
      '/admin/committee/seats': ({params}) => ({ count:53, counts:{ active:53, ended:53 },
        results:params.bucket === 'ended' ? [record] : [BOUND] })
    }))
    const {wrapper:w} = await mountPage(AdminSeats)
    const switchTo = async label => { await buttonOf(w,label).trigger('click'); await flush() }
    const lastParams = () => adminHttp.get.mock.calls.filter(c => c[0] === '/admin/committee/seats').at(-1)[1].params
    await switchTo('历史记录')
    w.findComponent({name:'PagerBar'}).vm.$emit('change', 3)
    await flush()
    expect(lastParams()).toMatchObject({ bucket:'ended', page:3 })
    await switchTo('当前任职')
    expect(lastParams()).toMatchObject({ bucket:'active', page:1 })
    await switchTo('历史记录')
    expect(lastParams()).toMatchObject({ bucket:'ended', page:3 })
    await switchTo('逐列核对')
    expect(w.findAll('th')).toHaveLength(17)
    expect(w.find('tbody').text()).toMatch(/13900000008.*管理员撤销.*2027-01-08/)
    await switchTo('详情')
    expect(document.querySelector('.seat-record .revoke')).toBeNull()
    expect(document.querySelector('.seat-record .save')).toBeNull()
    expect(document.querySelector('.seat-record').textContent).toContain('13900000008')
    w.unmount()
  })

  it('下调上限预警，取消不污染概览，保存只提交改动项', async () => {
    const w = await mountSeats([PENDING], { occupied:{MEMBER:4}, term_months_member:36 })
    const open = async () => { await buttonOf(w,'人数与任期').trigger('click'); await flush() }
    const setCap = async () => {
      w.findAllComponents({name:'ElInputNumber'})[4].vm.$emit('update:modelValue', 2)
      await flush()
    }
    await open()
    await setCap()
    expect(document.querySelector('.seat-config .warning').textContent).toContain('超额 2 席')
    document.querySelector('.seat-config .buttons button').click()
    await flush()
    expect(adminHttp.put).not.toHaveBeenCalled()
    expect(w.findAll('.capacities button')[2].text()).toContain('余 2 席')
    await open()
    expect(document.querySelector('.seat-config .save').disabled).toBe(true)
    await setCap()
    adminHttp.put.mockResolvedValue({})
    document.querySelector('.seat-config .save').click()
    await flush()
    expect(adminHttp.put).toHaveBeenCalledWith('/admin/committee/config', { cap_member:2 })
    w.unmount()
  })

  it('待生效变更沿用原开始日，提交发生冲突后必须重新预览', async () => {
    const future = { ...PENDING, effective:false, term_start:'2028-01-01', term_end:'2030-01-01' }
    const plan = { seat_id:future.id, previous:'MEMBER', previous_occupied:1, position:'CHAIR', term_months:12,
      holder:{name:'业主乙'}, occupied:0, cap:1, term_start:'2028-01-01', term_end:'2029-01-01', bind_state:'PENDING_BIND' }
    const w = await mountSeats([future], { cap_chair:1, term_months_chair:12, occupied:{ MEMBER:1, CHAIR:0 } })
    adminHttp.post.mockResolvedValue(plan)
    adminHttp.patch.mockRejectedValue({message:'任职信息或名额已变化'})
    await buttonOf(w,'管理').trigger('click')
    await flush()
    document.querySelector('.seat-record .buttons .el-button--primary').click()
    await flush()
    expect(adminHttp.post).toHaveBeenCalledWith('/admin/committee/seats/preview', {seat_id:2,position:'CHAIR'})
    expect(document.querySelector('.preview').textContent).toContain('2028-01-01 至 2029-01-01')
    document.querySelector('.seat-record .save').click()
    await flush()
    expect(adminHttp.patch).toHaveBeenCalledWith('/admin/committee/seats/2', {position:'CHAIR',expected:plan})
    expect(document.querySelector('.seat-record .save').disabled).toBe(true)
    expect(document.querySelector('.seat-record .warning').textContent).toContain('任职信息或名额已变化')
    w.unmount()
  })
})
