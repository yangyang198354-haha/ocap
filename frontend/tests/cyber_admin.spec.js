import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import ElementPlus, { ElMessageBox } from 'element-plus'
import Knowledge from '../src/admin/Cyber.vue'
import Audits from '../src/admin/CyberAudit.vue'
import { ADMIN_MENU, resolveActive } from '../src/layout/menus'
const api = vi.hoisted(() => ({ overview: vi.fn(), bulk: vi.fn(), documents: vi.fn(), upload: vi.fn(), update: vi.fn(), remove: vi.fn(), folders: vi.fn(), createFolder: vi.fn(), updateFolder: vi.fn(), deleteFolder: vi.fn(), renameDocument: vi.fn(), moveDocument: vi.fn(), audits: vi.fn(), review: vi.fn() }))
vi.mock('../src/shared/api', () => ({ cyberApi: api }))
let wrapper
const documentRow = { id: 3, title: '案件材料', revision: 2, version: 1, kind: 'CASE', state: 'READY', source_date: '2026-12-01', folder_id: null, folder_name: null }
const auditRow = { id: 'session-1', user_id: 8, question: '请查询案件进展', state: 'COMPLETE', delivery_state: 'ATTEMPTED_COMPLETE', sent_events: [{ type: 'delta', payload: { text: '已发送回答' } }, { type: 'sources', payload: { text: '非回答事件' } }], risk: { state: 'SUSPECTED', type: '诱导表述', evidence: '提问片段', reason: '需要复核', review_note: '原说明' }, expires_at: '2027-06-01T00:00:00Z' }
beforeEach(() => {
  vi.clearAllMocks()
  api.overview.mockResolvedValue({ scopes:{}, groups:[{kind:documentRow.kind,folder_id:documentRow.folder_id,total:1,ready:1}] })
  api.bulk.mockResolvedValue({ids:[3]})
  api.documents.mockResolvedValue({ results: [{ ...documentRow }], count: 1 })
  api.audits.mockResolvedValue({ results: [structuredClone(auditRow)], count: 1 })
  api.folders.mockResolvedValue({ folders: [], root_document_count: 1 })
  api.upload.mockResolvedValue({}); api.update.mockResolvedValue({}); api.remove.mockResolvedValue({}); api.review.mockResolvedValue({})
  api.createFolder.mockResolvedValue({ id: 1, name: '文件夹', parent_id: null, version: 1 }); api.updateFolder.mockResolvedValue({}); api.deleteFolder.mockResolvedValue({}); api.renameDocument.mockResolvedValue({}); api.moveDocument.mockResolvedValue({})
})
afterEach(() => { wrapper?.unmount(); vi.restoreAllMocks(); document.body.innerHTML = '' })
async function openUpload(){
  await button('上传资料').trigger('click')
  await flushPromises()
}
async function rowAction(label){
  await wrapper.find('.kb-more').trigger('click')
  await flushPromises()
  const item=[...document.querySelectorAll('.el-dropdown-menu__item')].find(el=>el.textContent.trim()===label)
  expect(item,label).toBeTruthy()
  item.click()
  await flushPromises()
}
const uploadDialog=()=>wrapper.find('form.kb-stack')
async function ready(component) { wrapper = mount(component, { global: { plugins: [ElementPlus] }, attachTo: document.body }); await flushPromises() }
const button = text => wrapper.findAll('button').find(item => item.text().includes(text))
async function choose(file) { const input = wrapper.find('input[type=file]'); Object.defineProperty(input.element, 'files', { value: [file], configurable: true }); await input.trigger('change') }
it('knowledge page loads only documents and exposes a separate navigation destination', async () => {
  await ready(Knowledge)
  expect(api.audits).not.toHaveBeenCalled()
  expect(wrapper.text()).toContain('知识库管理'); expect(wrapper.find('.el-table').exists()).toBe(true)
  expect(wrapper.text()).toContain('可检索'); expect(wrapper.text()).not.toContain('问答记录')
  const menu = ADMIN_MENU.find(item => item.key === 'admin.cyber')
  expect(menu.children.map(item => item.to)).toEqual(['/admin/cyber/knowledge', '/admin/cyber/audits', '/admin/cyber/provider-config'])
  expect(resolveActive(ADMIN_MENU, '/admin/cyber/audits').leaf.key).toBe('admin.cyber.audit')
})
it('upload infers a title and submits file and category without a manual date, then resets fields', async () => {
  await ready(Knowledge)
  await openUpload()
  expect(wrapper.find('[aria-label="资料日期"]').exists()).toBe(false)
  expect(wrapper.text()).toContain('资料日期自动记录为上传当天')
  const file = new File(['%PDF-'], '公开通知.pdf', { type: 'application/pdf' })
  await choose(file); expect(wrapper.find('[aria-label="资料标题"]').element.value).toBe('公开通知')
  await uploadDialog().trigger('submit'); await flushPromises()
  const form = api.upload.mock.calls[0][0]
  expect(form.get('file').name).toBe('公开通知.pdf'); expect(form.get('title')).toBe('公开通知'); expect(form.has('source_date')).toBe(false)
  expect(api.documents).toHaveBeenCalledTimes(2)
})
it('retries only failed files in a batch containing a UTF-8 text file', async () => {
  await ready(Knowledge)
  await openUpload()
  await choose(new File(['小区规则'], '规则.txt'))
  await choose(new File(['%PDF-'], '公告.pdf'))
  api.upload.mockResolvedValueOnce({}).mockRejectedValueOnce(new Error('队列已满'))
  await uploadDialog().trigger('submit')
  await flushPromises()
  expect(api.upload.mock.calls[0][0].get('file').name).toBe('规则.txt')
  expect(uploadDialog().text()).toContain('队列已满')
  expect(uploadDialog().text()).not.toContain('规则.txt')
  await uploadDialog().trigger('submit')
  await flushPromises()
  expect(api.upload.mock.calls.map(([data]) => data.get('file').name)).toEqual(['规则.txt', '公告.pdf', '公告.pdf'])
})
it('validates required file and allows only PDF or Word for case materials before uploading', async () => {
  await ready(Knowledge); await openUpload(); await uploadDialog().trigger('submit'); expect(api.upload).not.toHaveBeenCalled()
  await choose(new File(['image'], '案件.png')); await wrapper.find('[aria-label="资料分类"]').setValue('CASE')
  await uploadDialog().trigger('submit'); expect(wrapper.find('[role=alert]').text()).toContain('案件材料仅支持 PDF、Word（DOCX）'); expect(api.upload).not.toHaveBeenCalled()
  await choose(new File(['PK'], '案件.docx')); await uploadDialog().trigger('submit'); await flushPromises()
  expect(api.upload).toHaveBeenCalledTimes(1); expect(api.upload.mock.calls[0][0].get('kind')).toBe('CASE'); expect(api.upload.mock.calls[0][0].get('file').name).toBe('案件.docx')
})
it('edit preserves original file and passes the revision guard', async () => {
  await ready(Knowledge); await rowAction('编辑资料')
  await wrapper.find('[aria-label="资料标题"]').setValue('修改标题'); await uploadDialog().trigger('submit'); await flushPromises()
  const [id, form] = api.update.mock.calls[0]
  expect(id).toBe(3); expect(form.get('expected_revision')).toBe('2'); expect(form.has('file')).toBe(false); expect(form.get('title')).toBe('修改标题'); expect(form.has('source_date')).toBe(false)
  expect(api.upload).not.toHaveBeenCalled()
})
it('retains upload fields on failure and permits retry', async () => {
  api.upload.mockRejectedValueOnce(new Error('队列已满'))
  await ready(Knowledge); await openUpload(); await choose(new File(['%PDF-'], '资料.pdf')); await uploadDialog().trigger('submit'); await flushPromises()
  expect(wrapper.find('[role=alert]').text()).toBe('队列已满'); expect(wrapper.find('[aria-label="资料标题"]').element.value).toBe('资料')
  await uploadDialog().trigger('submit'); await flushPromises(); expect(api.upload).toHaveBeenCalledTimes(2)
})
it('deletion requires confirmation and reloads only after confirmation', async () => {
  const confirm = vi.spyOn(ElMessageBox, 'confirm').mockRejectedValueOnce('cancel').mockResolvedValueOnce('confirm')
  await ready(Knowledge); await rowAction('移入回收站'); await flushPromises(); expect(api.bulk).not.toHaveBeenCalled()
  await rowAction('移入回收站'); await flushPromises(); expect(confirm).toHaveBeenCalledTimes(2); expect(api.bulk).toHaveBeenCalledWith({action:'trash',items:[{id:3,version:1}]})
})
it('audit page displays a table and filters without loading knowledge documents', async () => {
  await ready(Audits); expect(api.documents).not.toHaveBeenCalled(); expect(wrapper.find('.el-table').exists()).toBe(true)
  await wrapper.find('[aria-label="用户编号"]').setValue('8'); await wrapper.find('select').setValue('COMPLETE'); await wrapper.find('form').trigger('submit'); await flushPromises()
  expect(api.audits).toHaveBeenLastCalledWith({ page: 1, page_size: 20, user_id: 8, state: 'COMPLETE' })
  await button('重置').trigger('click'); await flushPromises(); expect(api.audits).toHaveBeenLastCalledWith({ page: 1, page_size: 20, user_id: undefined, state: undefined })
})
it('audit detail shows only emitted answer deltas and saves review with entered note', async () => {
  await ready(Audits); await button('查看与复核').trigger('click'); await flushPromises()
  const dialog = document.querySelector('.cyber-audit-dialog')
  expect(dialog.textContent).toContain('已发送回答'); expect(dialog.textContent).not.toContain('非回答事件'); expect(dialog.textContent).toContain('提问片段')
  const input = dialog.querySelector('textarea'); input.value = '核实为正常咨询'; input.dispatchEvent(new Event('input', { bubbles: true }))
  await flushPromises(); [...dialog.querySelectorAll('button')].find(item => item.textContent.includes('纠正为误报')).click(); await flushPromises()
  expect(api.review).toHaveBeenCalledWith('session-1', { result: 'FALSE_POSITIVE', note: '核实为正常咨询' }); expect(dialog.textContent).toContain('当前结果：纠正为误报')
})
it('pending risk analysis cannot be reviewed', async () => {
  api.audits.mockResolvedValue({ results: [{ ...auditRow, risk: null }], count: 1 })
  await ready(Audits); await button('查看与复核').trigger('click'); await flushPromises()
  const dialog = document.querySelector('.cyber-audit-dialog')
  expect(dialog.textContent).toContain('暂不能复核'); expect([...dialog.querySelectorAll('button')].find(item => item.textContent.includes('确认疑似记录')).disabled).toBe(true)
  expect(api.review).not.toHaveBeenCalled()
})

it('distinguishes complete audit persistence from interrupted checkpoints',async()=>{
  api.audits.mockResolvedValue({results:[{...auditRow,audit_persistence:[
    {attempt:1,state:'INTERRUPTED',batch_count:4},{attempt:2,state:'FINAL',batch_count:12}]}],count:1})
  await ready(Audits); await button('查看与复核').trigger('click'); await flushPromises()
  const text=document.querySelector('.cyber-audit-dialog').textContent
  expect(text).toContain('执行中断，保留最后检查点')
  expect(text).toContain('已完整落库')
  expect(text).toContain('已提交 12 批')
  expect(text).toContain('不能将检查点视为完整结果')
})
it('paging keeps applied audit filters while draft fields are being edited', async () => {
  api.audits.mockResolvedValue({ results: [structuredClone(auditRow)], count: 21 })
  await ready(Audits); await wrapper.find('[aria-label="用户编号"]').setValue('8'); await wrapper.find('form').trigger('submit'); await flushPromises()
  await wrapper.find('[aria-label="用户编号"]').setValue('99'); await wrapper.get('.btn-next').trigger('click'); await flushPromises()
  expect(api.audits).toHaveBeenLastCalledWith({ page: 2, page_size: 20, user_id: 8, state: undefined })
})

it('separates numeric timing metrics from ordinary traces', async () => {
  const { timingRows, timingLabels } = await import('../src/admin/cyberAdmin')
  const record = { trace: [
    {tool:'db_query',elapsed_ms:12,hit_count:30},
    {tool:'provider_retry',elapsed_ms:250,hit_count:1},
    {tool:'model_chat',elapsed_ms:300,hit_count:0}
  ]}
  expect(timingRows(record)).toHaveLength(2)
  expect(timingLabels[timingRows(record)[0].tool]).toBe('编排 SQL 执行')
  expect(timingRows({})).toEqual([])
})

it('renders timing diagnostics in the audit detail dialog', async () => {
  api.audits.mockResolvedValue({results:[{...auditRow,trace:[{tool:'provider_headers',stage:'review',elapsed_ms:1200,hit_count:2,details:{}}]}],count:1})
  await ready(Audits); await button('查看与复核').trigger('click'); await flushPromises()
  const dialog=document.querySelector('.cyber-audit-dialog')
  expect(dialog.textContent).toContain('耗时诊断')
  expect(dialog.textContent).toContain('等待模型响应头')
  expect(dialog.textContent).toContain('1200 ms')
  expect(dialog.textContent).toContain('SQL 不含事务提交耗时')
})
