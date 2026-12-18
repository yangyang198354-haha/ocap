// ocap_owner_auth_v2 GROUP_D：小程序页面行为（MOD-118）。TC-MP-504 起。
// 页面脚本与模板经 @vue/test-utils 编译挂载；uni 为桩（setup.js），不代表微信真机行为；小程序构建与真机未验证（M-SD-006）。
import { describe, expect, it } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { byText, mountPage, requests } from './helpers.js'
import Units from '../pages/units/index.vue'
import UnitPicker from '../components/UnitPicker.vue'

const toasts = () => uni.showToast.mock.calls.map((c) => c[0].title)
const HOUSING = { summary: { code: 'GUEST', label: '游客' }, pending_review_count: 0, units: [] }
const ME = { profile: { id: 1, nickname: '张三', phone: '138****0000' }, identities: { is_guest: true, units: [], labels: [], summary: { code: 'GUEST', label: '游客' }, committee: null } }

/** 可返回非 200 状态的 uni.request 桩：table 值为 [statusCode, body] 或 body；未登记 404。 */
function respond(table) {
  uni.request.mockImplementation(({ url, method, data, success }) => {
    const path = url.replace(/^\/api\/v1/, '')
    const key = `${method} ${path}`
    const hit = table[key]
    if (hit === undefined) return success({ statusCode: 404, data: { code: 'NOT_FOUND', message: `未预期的请求 ${key}` } })
    const [statusCode, body] = Array.isArray(hit) ? hit : [200, typeof hit === 'function' ? hit(data) : hit]
    return success({ statusCode, data: body })
  })
}

const base = (over = {}) => ({
  'GET /me': ME, 'GET /me/housing': HOUSING, 'GET /resident-applications/to-review': [],
  'GET /resident-applications/mine': [], 'GET /appeals/mine': [], 'GET /units/options': { options: [] }, ...over
})
const NAME_PLACEHOLDER = '请输入本人姓名'
const certifyButton = wrapper => wrapper.get('.dock button')
const inputs = (wrapper) => ({
  name: wrapper.findAll('input').find((i) => i.attributes('placeholder') === NAME_PLACEHOLDER),
  owner: wrapper.findAll('input').find((i) => i.attributes('placeholder') === '产权人名字')
})
const certifyPosts = () => requests().filter((r) => r.method === 'POST' && r.path === '/certifications')
const pickUnit = async (wrapper, id = 7, index = 0, label = '1栋1单元902号') => {
  const picker = wrapper.findAllComponents(UnitPicker)[index]
  picker.vm.$emit('update:modelValue', id)
  picker.vm.$emit('change', { unit_id: id, specific_part: label, label })
  await flushPromises()
  if (wrapper.find('.dock').exists()) await certifyButton(wrapper).trigger('click')
}

describe('小程序 我的房屋：姓名核对与申诉', () => {
  it('TC-MP-504 / AC-200-02：未选房号提示"请先选择房号"；姓名为空/纯空格提示"请输入姓名"；都不发认证请求', async () => {
    respond(base())
    const { wrapper } = await mountPage(Units, { query: { view: 'owner' } })
    await certifyButton(wrapper).trigger('click')
    await flushPromises()
    expect(toasts()).toContain('请先选择房号')
    await pickUnit(wrapper)
    await inputs(wrapper).name.setValue('   ')
    await certifyButton(wrapper).trigger('click')
    await flushPromises()
    expect(toasts()).toContain('请输入姓名')
    expect(certifyPosts()).toHaveLength(0)
  })

  it('TC-MP-505 / AC-200-01：姓名去首尾空格，POST /certifications {unit_id, name}；成功提示中文身份', async () => {
    respond(base({ 'POST /certifications': { unit_id: 7, role: 'HEAD' } }))
    const { wrapper } = await mountPage(Units, { query: { view: 'owner' } })
    await pickUnit(wrapper, 7)
    await inputs(wrapper).name.setValue('  张三 ')
    await certifyButton(wrapper).trigger('click')
    await flushPromises()
    expect(certifyPosts()[0].data).toEqual({ unit_id: 7, name: '张三' })
    expect(toasts()).toContain('认证成功，身份：户主')
  })

  it('TC-MP-506 / AC-201-01/02、AC-199-04：OWNER_NOT_MATCHED → 显示核对未通过面板，不显示服务端文案里的清册信息；选择上传资料并带入姓名与房屋', async () => {
    respond(base({ 'POST /certifications': [422, { code: 'OWNER_NOT_MATCHED', message: '清册该户业主为李某某 138****0001', details: { appeal_available: true } }] }))
    const { wrapper } = await mountPage(Units, { query: { view: 'owner' } })
    await pickUnit(wrapper, 7)
    await inputs(wrapper).name.setValue('张三')
    await certifyButton(wrapper).trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('未能通过业主清册核对')
    expect(byText(wrapper, 'button', '更换手机号')).toBeTruthy()
    expect(toasts().join('|')).not.toMatch(/李某某|138/)
    expect(wrapper.text()).not.toContain('李某某')
    await byText(wrapper, 'button', '上传产权证明申请认证').trigger('click')
    await flushPromises()
    expect(inputs(wrapper).owner.element.value).toBe('张三')
    expect(wrapper.text()).toContain('已带入房屋：1栋1单元902号')
  })

  it('TC-MP-512：未绑定手机号点认证——不发认证请求，显示绑定/上传资料两个选择；去绑定手机号携带房屋与姓名参数', async () => {
    const unbound = { ...ME, profile: { ...ME.profile, phone: null } }
    respond(base({ 'GET /me': unbound }))
    const { wrapper } = await mountPage(Units, { query: { view: 'owner' } })
    await pickUnit(wrapper, 7)
    await inputs(wrapper).name.setValue('杨扬')
    await certifyButton(wrapper).trigger('click')
    await flushPromises()
    expect(certifyPosts()).toHaveLength(0)
    expect(wrapper.text()).toContain('绑定手机号，可能可免资料快速认证')
    expect(byText(wrapper, 'button', '上传产权证明申请认证')).toBeTruthy()
    await byText(wrapper, 'button', '去绑定手机号').trigger('click')
    await flushPromises()
    const call = uni.navigateTo.mock.calls.map((c) => c[0].url).find((url) => url.startsWith('/pages/phone/index'))
    expect(call).toContain('return=units-certify')
    expect(call).toContain('unit_id=7')
    expect(call).toContain(`name=${encodeURIComponent('杨扬')}`)
    expect(call).toContain(`unit=${encodeURIComponent('1栋1单元902号')}`)
  })

  it('TC-MP-513：未绑定手机号选择上传产权证明——切到认证申请页，姓名与房屋预填', async () => {
    const unbound = { ...ME, profile: { ...ME.profile, phone: null } }
    respond(base({ 'GET /me': unbound }))
    const { wrapper } = await mountPage(Units, { query: { view: 'owner' } })
    await pickUnit(wrapper, 7)
    await inputs(wrapper).name.setValue('杨扬')
    await certifyButton(wrapper).trigger('click')
    await flushPromises()
    await byText(wrapper, 'button', '上传产权证明申请认证').trigger('click')
    await flushPromises()
    expect(inputs(wrapper).owner.element.value).toBe('杨扬')
    expect(wrapper.text()).toContain('已带入房屋：1栋1单元902号')
  })

  it('TC-MP-507 / AC-199-02、AC-201-04：申诉——产权人名字为空提示"请输入产权人名字"；有名字无资料提示"请先选择产权证明"；都不发 POST /appeals', async () => {
    respond(base())
    const { wrapper } = await mountPage(Units, { query: { tab: 'appeal' } })
    await pickUnit(wrapper, 7)
    await byText(wrapper, 'button', '提交申请').trigger('click')
    await flushPromises()
    expect(toasts()).toContain('请输入产权人名字')
    await inputs(wrapper).owner.setValue('王五')
    await byText(wrapper, 'button', '提交申请').trigger('click')
    await flushPromises()
    expect(toasts()).toContain('请先选择产权证明')
    expect(requests().filter((r) => r.path === '/appeals')).toHaveLength(0)
  })

  it('TC-MP-508 / AC-199-01、OQ-06：多图上传——chooseImage 剩余张数递减（5→3），逐张 uploadFile(APPEAL_PROOF)，提交 {unit_id, owner_name, proof_ids}；满 5 张后不再弹选择', async () => {
    respond(base({ 'POST /appeals': { id: 3, status: 'PENDING' } }))
    let n = 0
    uni.uploadFile.mockImplementation(({ success }) => success({ statusCode: 201, data: JSON.stringify({ id: `att-${++n}` }) }))
    const { wrapper } = await mountPage(Units, { query: { tab: 'appeal' } })
    await pickUnit(wrapper, 7)
    uni.chooseImage.mockImplementation(({ success, count }) => success({ tempFiles: Array.from({ length: Math.min(count, 2) }, (_, i) => ({ path: '/tmp/' + uni.chooseImage.mock.calls.length + '-' + i + '.png' })) }))
    await byText(wrapper, 'button', '选择产权证明').trigger('click')
    await flushPromises()
    expect(uni.chooseImage.mock.calls[0][0].count).toBe(5)
    expect(uni.uploadFile).not.toHaveBeenCalled()
    await byText(wrapper, 'button', '选择产权证明').trigger('click')
    await flushPromises()
    expect(uni.chooseImage.mock.calls[1][0].count).toBe(3)
    await byText(wrapper, 'button', '选择产权证明').trigger('click')
    await flushPromises()
    expect(uni.chooseImage.mock.calls[2][0].count).toBe(1)
    expect(n).toBe(0)
    uni.chooseImage.mockClear()
    await byText(wrapper, 'button', '选择产权证明').trigger('click')
    await flushPromises()
    expect(uni.chooseImage).not.toHaveBeenCalled()
    expect(toasts()).toContain('最多选择 5 份产权证明')
    await inputs(wrapper).owner.setValue(' 王五 ')
    await byText(wrapper, 'button', '提交申请').trigger('click')
    await flushPromises()
    const post = requests().find((r) => r.method === 'POST' && r.path === '/appeals')
    expect(post.data).toEqual({ unit_id: 7, owner_name: '王五', proof_ids: ['att-1', 'att-2', 'att-3', 'att-4', 'att-5'] })
    expect(toasts()).toContain('认证申请已提交')
  })

  it('TC-MP-509 / IFC-314：提示文案不再要求先绑定手机号；无手机号也可输入产权人名字申诉', async () => {
    respond(base())
    const { wrapper } = await mountPage(Units, { query: { view: 'owner' } })
    await pickUnit(wrapper)
    expect(wrapper.text()).toContain('未绑定手机号时，可直接提交产权证明')
    expect(wrapper.text()).not.toMatch(/请先绑定手机号/)
  })
})

describe('小程序 UnitPicker：商铺第二级显示名', () => {
  it('楼栋切换后忽略前一次慢响应，提交前显示完整房屋位置', async () => {
    let stale
    uni.request.mockImplementation(({data,success}) => {
      if (data.building === '1栋') { stale = success; return }
      const body = data.building
        ? {level:'room',options:[{value:'302',unit_id:302}]}
        : {level:'building',options:[{value:'1栋'},{value:'2栋'}]}
      success({statusCode:200,data:body})
    })
    const { wrapper } = await mountPage(UnitPicker)
    await wrapper.find('picker').trigger('change',{detail:{value:0}})
    await wrapper.find('picker').trigger('change',{detail:{value:1}})
    stale({statusCode:200,data:{level:'room',options:[{value:'101',unit_id:101}]}})
    await flushPromises()
    await wrapper.findAll('picker').at(-1).trigger('change',{detail:{value:0}})
    expect(wrapper.emitted('change')[0][0]).toMatchObject({unit_id:302,specific_part:'楼栋 2栋 · 房号 302'})
  })

  const optionsFor = (params) => {
    const key = [params.building, params.unit_no].filter((v) => v !== undefined).join('|')
    return {
      '': { level: 'building', skipped: [], has_empty: false, options: [{ value: '1' }, { value: '地下车位' }, { value: '商铺' }] },
      '商铺': { level: 'unit_no', skipped: [], has_empty: false, level_label: '楼栋/门牌', options: [{ value: '1栋' }, { value: '建设南路142号' }] },
      '1': { level: 'unit_no', skipped: [], has_empty: false, options: [{ value: '1' }] }
    }[key]
  }
  const mountPicker = async () => {
    uni.request.mockImplementation(({ data, success }) => {
      success({ statusCode: 200, data: optionsFor(data || {}) })
    })
    const { wrapper } = await mountPage(UnitPicker)
    await flushPromises()
    return wrapper
  }

  it('TC-MP-510 / IFC-300、AC-194-01/04：选"商铺"后第二级标签为"楼栋/门牌"；改选 1 栋后复位为"单元"', async () => {
    const wrapper = await mountPicker()
    const pickers = () => wrapper.findAll('picker')
    expect(pickers()).toHaveLength(2) // 楼栋 + 房号
    await pickers()[0].trigger('change', { detail: { value: 2 } })
    await flushPromises()
    expect(wrapper.text()).toContain('楼栋/门牌：请选择')
    expect(wrapper.text()).not.toContain('单元：')
    await pickers()[0].trigger('change', { detail: { value: 0 } })
    await flushPromises()
    expect(wrapper.text()).toContain('单元：请选择')
    expect(wrapper.text()).not.toContain('楼栋/门牌：')
  })

  it('TC-MP-511 / IFC-152：单元与楼层选项无 label 字段时 picker 回退显示 value，不出现 null/undefined', async () => {
    const responses = {
      '': { level: 'building', skipped: [], has_empty: false, options: [{ value: '1栋' }, { value: '2栋' }] },
      '1栋': { level: 'unit_no', skipped: [], has_empty: false, options: [{ value: '1单元' }, { value: '2单元' }] },
      '1栋|2单元': { level: 'floor', skipped: [], has_empty: false, options: [{ value: '1层' }, { value: '2层' }] },
      '1栋|2单元|1层': {
        level: 'room', skipped: [], has_empty: false,
        options: [{ unit_id: 11, value: '101', label: '101（住宅 80 ㎡）' }]
      }
    }
    uni.request.mockImplementation(({ data, success }) => {
      const key = [data?.building, data?.unit_no, data?.floor].filter((v) => v !== undefined).join('|')
      success({ statusCode: 200, data: responses[key] })
    })
    const { wrapper } = await mountPage(UnitPicker)
    await flushPromises()
    const pickers = () => wrapper.findAll('picker')
    await pickers()[0].trigger('change', { detail: { value: 0 } })
    await flushPromises()
    expect(pickers()).toHaveLength(3) // 楼栋 + 单元 + 房号
    const unitRange = String(wrapper.vm.$.setupState.unitLabels)
    expect(unitRange).toBe('1单元,2单元')
    await pickers()[1].trigger('change', { detail: { value: 1 } })
    await flushPromises()
    const floorRange = String(wrapper.vm.$.setupState.floorLabels)
    expect(floorRange).toBe('1层,2层')
    expect(wrapper.text()).toContain('单元：2单元')
    expect(wrapper.text()).not.toContain('null')
  })
})
