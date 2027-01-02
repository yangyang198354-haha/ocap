// ocap_owner_auth_v2 GROUP_D：小程序页面行为（MOD-118）。TC-MP-504 起。
// 页面脚本与模板经 @vue/test-utils 编译挂载；uni 为桩（setup.js），不代表微信真机行为；小程序构建与真机未验证（M-SD-006）。
import { describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { byText, mountPage, requests } from './helpers.js'
import Units from '../pages/units/index.vue'
import UnitPicker from '../components/UnitPicker.vue'

const toasts = () => uni.showToast.mock.calls.map((c) => c[0].title)
const photo = (name, size = 1024) => ({ tempFiles: [{ tempFilePath: '/tmp/' + name + '.jpg', size, fileType: 'image' }] })
async function tap(wrapper, label) {
  await byText(wrapper, 'button', label).trigger('click')
  await flushPromises()
}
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
  owner: wrapper.findAll('input').find((i) => i.attributes('placeholder') === '请输入产权人姓名')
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
    expect(toasts()).toContain('房屋关联成功，身份：户主')
  })

  it('TC-MP-506 / AC-201-01/02、AC-199-04：OWNER_NOT_MATCHED → 显示核对未通过面板，不显示服务端文案里的清册信息；选择上传资料并带入姓名与房屋', async () => {
    respond(base({ 'POST /certifications': [422, { code: 'OWNER_NOT_MATCHED', message: '清册该户业主为李某某 138****0001', details: { appeal_available: true } }] }))
    const { wrapper } = await mountPage(Units, { query: { view: 'owner' } })
    await pickUnit(wrapper, 7)
    await inputs(wrapper).name.setValue('张三')
    await certifyButton(wrapper).trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('暂未完成房屋关联')
    expect(wrapper.text()).toContain('当前信息暂无法自动关联该房屋')
    expect(wrapper.text()).not.toContain('清册')
    expect(byText(wrapper, 'button', '返回修改')).toBeTruthy()
    expect(byText(wrapper, 'button', '更换手机号')).toBeTruthy()
    expect(toasts().join('|')).not.toMatch(/李某某|138/)
    expect(wrapper.text()).not.toContain('李某某')
    await byText(wrapper, 'button', '提交证明材料').trigger('click')
    await flushPromises()
    expect(inputs(wrapper).owner.element.value).toBe('张三')
    expect(wrapper.text()).toContain('建议遮挡与本次申请无关的个人敏感信息')
    expect(wrapper.text()).not.toMatch(/清册|产权认定|权属证明/)
    expect(wrapper.text()).toContain('已选择房屋：1栋1单元902号')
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
    expect(wrapper.text()).toContain('绑定手机号后可尝试自动关联')
    expect(byText(wrapper, 'button', '提交证明材料')).toBeTruthy()
    await byText(wrapper, 'button', '去绑定手机号').trigger('click')
    await flushPromises()
    const call = uni.navigateTo.mock.calls.map((c) => c[0].url).find((url) => url.startsWith('/pages/phone/index'))
    expect(call).toContain('return=units-certify')
    expect(call).toContain('unit_id=7')
    expect(call).toContain(`name=${encodeURIComponent('杨扬')}`)
    expect(call).toContain(`unit=${encodeURIComponent('1栋1单元902号')}`)
  })

  it('TC-MP-513：未绑定手机号选择上传房屋证明材料——切到认证申请页，姓名与房屋预填', async () => {
    const unbound = { ...ME, profile: { ...ME.profile, phone: null } }
    respond(base({ 'GET /me': unbound }))
    const { wrapper } = await mountPage(Units, { query: { view: 'owner' } })
    await pickUnit(wrapper, 7)
    await inputs(wrapper).name.setValue('杨扬')
    await certifyButton(wrapper).trigger('click')
    await flushPromises()
    await byText(wrapper, 'button', '提交证明材料').trigger('click')
    await flushPromises()
    expect(inputs(wrapper).owner.element.value).toBe('杨扬')
    expect(wrapper.text()).toContain('已选择房屋：1栋1单元902号')
  })

  it('TC-MP-507 / AC-199-02、AC-201-04：未填写产权人名字或未添加图片时提示并阻止提交', async () => {
    respond(base())
    const { wrapper } = await mountPage(Units, { query: { tab: 'appeal' } })
    await pickUnit(wrapper, 7)
    await byText(wrapper, 'button', '提交申请').trigger('click')
    await flushPromises()
    expect(toasts()).toContain('请输入产权人姓名')
    await inputs(wrapper).owner.setValue('王五')
    await byText(wrapper, 'button', '提交申请').trigger('click')
    await flushPromises()
    expect(toasts()).toContain('请先拍摄或选择房屋证明材料')
    expect(requests().filter((r) => r.path === '/appeals')).toHaveLength(0)
  })

  it('TC-MP-508 / AC-199-01：最多拍 5 张，可预览、删除、补拍，提交时按顺序上传', async () => {
    respond(base({ 'POST /appeals': { id: 3, status: 'PENDING' } }))
    let n = 0
    uni.uploadFile.mockImplementation(({ success }) => success({ statusCode: 201, data: JSON.stringify({ id: `att-${++n}` }) }))
    const { wrapper } = await mountPage(Units, { query: { tab: 'appeal' } })
    await pickUnit(wrapper, 7)
    uni.chooseMedia.mockImplementation(async () => photo(uni.chooseMedia.mock.calls.length))
    for (let i = 0; i < 5; i++) await tap(wrapper, '拍照上传')
    expect(byText(wrapper, 'button', '拍照上传')).toBeUndefined()
    expect(wrapper.text()).toContain('已添加 5 张')
    await wrapper.findAll('.proof-preview')[1].trigger('click')
    expect(uni.previewImage).toHaveBeenCalledWith(expect.objectContaining({
      current: '/tmp/2.jpg', urls: [1,2,3,4,5].map(i => '/tmp/' + i + '.jpg')
    }))
    await tap(wrapper, '删除')
    await tap(wrapper, '拍照上传')
    expect(uni.uploadFile).not.toHaveBeenCalled()
    await inputs(wrapper).owner.setValue(' 王五 ')
    await byText(wrapper, 'button', '提交申请').trigger('click')
    await flushPromises()
    const post = requests().find((r) => r.method === 'POST' && r.path === '/appeals')
    expect(post.data).toEqual({ unit_id: 7, owner_name: '王五', proof_ids: ['att-1', 'att-2', 'att-3', 'att-4', 'att-5'] })
    expect(uni.uploadFile.mock.calls.map(([o]) => o.filePath)).toEqual([2,3,4,5,6].map(i => '/tmp/' + i + '.jpg'))
    expect(toasts()).toContain('房屋关联申请已提交')
  })

  it('无后缀和带查询串的证明图片按真实类型上传，只清理副本', async () => {
    respond(base({ 'POST /appeals': { id: 3, status: 'PENDING' } }))
    const { wrapper } = await mountPage(Units, { query: { tab: 'appeal' } })
    await pickUnit(wrapper)
    await inputs(wrapper).owner.setValue('王五')
    const paths = ['/tmp/picture', '/tmp/test.jpg?tmp=1']
    const deleted = []
    uni.chooseMedia.mockResolvedValueOnce({ tempFiles: paths.map(tempFilePath => ({ tempFilePath, size: 1024 })) })
    uni.getImageInfo = ({ success }) => success({ type: 'png' })
    uni.getFileSystemManager = () => ({
      copyFile: ({ success }) => success(), unlinkSync: path => deleted.push(path)
    })
    vi.stubGlobal('wx', { env: { USER_DATA_PATH: '/owned' } })
    let id = 0
    uni.uploadFile.mockImplementation(({ success }) => success({ statusCode: 201, data: JSON.stringify({ id: ++id }) }))
    try {
      await tap(wrapper, '从相册选择')
      expect(wrapper.findAll('.proof-thumb').map(el => el.attributes('src'))).toEqual(paths)
      expect(uni.uploadFile).not.toHaveBeenCalled()
      await tap(wrapper, '提交申请')
      expect(deleted).toHaveLength(2)
      expect(deleted).toEqual(uni.uploadFile.mock.calls.map(([opt]) => opt.filePath))
      expect(deleted.every(path => path.startsWith('/owned/ocap-upload-') && path.endsWith('.png'))).toBe(true)
    } finally {
      vi.unstubAllGlobals()
      delete uni.getImageInfo
      delete uni.getFileSystemManager
      wrapper.unmount()
    }
  })

  it('拍照和相册多选共用 5 张上限，删除后可补选，提交时按顺序上传', async () => {
    respond(base({ 'POST /appeals': { id: 3, status: 'PENDING' } }))
    let id = 0
    uni.uploadFile.mockImplementation(({ success }) => success({ statusCode: 201, data: JSON.stringify({ id: ++id }) }))
    const { wrapper } = await mountPage(Units, { query: { tab: 'appeal' } })
    await pickUnit(wrapper)
    await inputs(wrapper).owner.setValue('王五')
    uni.chooseMedia.mockResolvedValueOnce(photo('camera'))
      .mockResolvedValueOnce({ tempFiles: ['a.jpg', 'b.PNG', 'c.jpeg', 'd.jpg', 'extra.jpg'].map(name => ({
        tempFilePath: '/tmp/' + name, fileType: 'image', size: 1024
      })) })
      .mockResolvedValueOnce(photo('last'))
    await tap(wrapper, '拍照上传')
    await tap(wrapper, '从相册选择')
    expect(uni.chooseMedia).toHaveBeenNthCalledWith(2, expect.objectContaining({
      count: 4, sourceType: ['album'], mediaType: ['image']
    }))
    expect(wrapper.findAll('.proof-thumb')).toHaveLength(5)
    expect(wrapper.find('.proof-actions').exists()).toBe(false)
    await tap(wrapper, '删除')
    await tap(wrapper, '从相册选择')
    expect(uni.chooseMedia).toHaveBeenLastCalledWith(expect.objectContaining({ count: 1, sourceType: ['album'] }))
    expect(uni.uploadFile).not.toHaveBeenCalled()
    await tap(wrapper, '提交申请')
    expect(uni.uploadFile.mock.calls.map(([o]) => o.filePath)).toEqual([
      '/tmp/a.jpg', '/tmp/b.PNG', '/tmp/c.jpeg', '/tmp/d.jpg', '/tmp/last.jpg'
    ])
  })

  it('相册取消或无权限可重试，多选时保留有效图片并提示跳过项', async () => {
    respond(base())
    const { wrapper } = await mountPage(Units, { query: { tab: 'appeal' } })
    uni.chooseMedia.mockRejectedValueOnce({ errMsg: 'chooseMedia:fail cancel' })
      .mockRejectedValueOnce({ errMsg: 'chooseMedia:fail permission denied' })
      .mockResolvedValueOnce({ tempFiles: [photo('ok').tempFiles[0], photo('large', 10485761).tempFiles[0]] })
      .mockResolvedValueOnce(photo('ok'))
      .mockResolvedValueOnce({ tempFiles: [{ tempFilePath: '/tmp/unsupported.gif', fileType: 'image' }] })
    await tap(wrapper, '从相册选择')
    expect(toasts()).toEqual([])
    await tap(wrapper, '从相册选择')
    expect(uni.showModal).toHaveBeenCalledWith(expect.objectContaining({ title: '无法访问相册' }))
    for (let i = 0; i < 3; i++) await tap(wrapper, '从相册选择')
    expect(toasts()).toEqual(['已跳过超过 10 MB 的图片', '已跳过重复图片', '仅支持 JPG 或 PNG 图片'])
    expect(wrapper.findAll('.proof-thumb')).toHaveLength(1)
    expect(wrapper.get('.proof-thumb').attributes('src')).toBe('/tmp/ok.jpg')
    expect(uni.uploadFile).not.toHaveBeenCalled()
  })

  it('取消、超限、拒绝授权或拍照失败时保留原照片，允许重试', async () => {
    respond(base())
    const { wrapper } = await mountPage(Units, { query: { tab: 'appeal' } })
    uni.chooseMedia.mockResolvedValueOnce(photo('original', 10 * 1024 * 1024))
      .mockRejectedValueOnce({ errMsg: 'chooseMedia:fail cancel' })
      .mockResolvedValueOnce(photo('large', 10 * 1024 * 1024 + 1))
      .mockRejectedValueOnce({ errno: 112 })
      .mockRejectedValueOnce({ errMsg: 'chooseMedia:fail privacy permission is not authorized' })
      .mockRejectedValueOnce({ errMsg: 'chooseMedia:fail auth deny' })
      .mockRejectedValueOnce({ errMsg: 'chooseMedia:fail internal error' })
      .mockResolvedValueOnce({ tempFiles: [] })
    await tap(wrapper, '拍照上传')
    await tap(wrapper, '重拍')
    expect(toasts()).toEqual([])
    for (let i = 0; i < 6; i++) await tap(wrapper, '重拍')
    expect(toasts()).toEqual(['照片超过 10 MB，请重拍', '图片相关的隐私保护配置未生效，请联系管理员',
      '请先在微信弹窗中同意隐私授权后再试', '拍照失败，请稍后重试', '未获取到照片，请重拍'])
    expect(uni.showModal).toHaveBeenCalledWith(expect.objectContaining({ title: '无法使用相机' }))
    expect(wrapper.get('.proof-thumb').attributes('src')).toBe('/tmp/original.jpg')
    expect(uni.uploadFile).not.toHaveBeenCalled()
  })

  it('提交失败后重拍，只重新上传更换的照片，不复用旧编号', async () => {
    respond(base({ 'POST /appeals': [500, { message: '重试' }] }))
    let id = 0
    uni.uploadFile.mockImplementation(({ success }) => success({ statusCode: 201, data: JSON.stringify({ id: ++id }) }))
    const { wrapper } = await mountPage(Units, { query: { tab: 'appeal' } })
    await pickUnit(wrapper)
    await inputs(wrapper).owner.setValue('王五')
    uni.chooseMedia.mockResolvedValueOnce(photo('old')).mockResolvedValueOnce(photo('keep')).mockResolvedValueOnce(photo('new'))
    await tap(wrapper, '拍照上传')
    await tap(wrapper, '拍照上传')
    await tap(wrapper, '提交申请')
    await tap(wrapper, '重拍')
    expect(id).toBe(2)
    respond(base({ 'POST /appeals': { id: 3, status: 'PENDING' } }))
    await tap(wrapper, '提交申请')
    expect(uni.uploadFile.mock.calls.map(([o]) => o.filePath)).toEqual(['/tmp/old.jpg', '/tmp/keep.jpg', '/tmp/new.jpg'])
    expect(requests().filter(r => r.path === '/appeals').at(-1).data.proof_ids).toEqual([3, 2])
  })

  it('TC-MP-509 / IFC-314：提示文案不再要求先绑定手机号；无手机号也可输入产权人名字申诉', async () => {
    respond(base())
    const { wrapper } = await mountPage(Units, { query: { view: 'owner' } })
    await pickUnit(wrapper)
    expect(wrapper.text()).toContain('未绑定手机号时，可直接提交证明材料')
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
