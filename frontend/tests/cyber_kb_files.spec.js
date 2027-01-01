import { readFileSync } from 'node:fs'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import ElementPlus, { ElMessageBox } from 'element-plus'
import Knowledge from '../src/admin/Cyber.vue'
import AuditAdmin from '../src/admin/AdminAudit.vue'
import { flattenFolders, folderOptions, detailSummary } from '../src/admin/cyberAdmin'

const api = vi.hoisted(() => ({
  retrieve: vi.fn(), document: vi.fn(), chunks: vi.fn(), tasks: vi.fn(), overview: vi.fn(), bulk: vi.fn(), documents: vi.fn(), upload: vi.fn(), update: vi.fn(), remove: vi.fn(),
  folders: vi.fn(), createFolder: vi.fn(), updateFolder: vi.fn(), deleteFolder: vi.fn(),
  renameDocument: vi.fn(), moveDocument: vi.fn()
}))
const adminApi = vi.hoisted(() => ({ auditLogs: vi.fn(), systemConfig: vi.fn(), updateSystemConfig: vi.fn() }))
vi.mock('../src/shared/api', () => ({ cyberApi: api, admin: adminApi }))

let wrapper
const folderTree = [{
  id: 5, name: '法律法规', parent_id: null, version: 2, document_count: 1,
  children: [{ id: 6, name: '2026', parent_id: 5, version: 1, document_count: 0, children: [] }]
}]
const documentRow = {
  id: 3, title: '条例汇编', revision: 2, version: 3, kind: 'GENERAL', state: 'READY',
  source_date: '2026-12-01', folder_id: 5, folder_name: '法律法规'
}

beforeEach(() => {
  vi.clearAllMocks()
  api.overview.mockResolvedValue({ scopes:{}, groups:[{kind:documentRow.kind,folder_id:documentRow.folder_id,total:1,ready:1}] })
  api.bulk.mockResolvedValue({ids:[3]})
  api.folders.mockResolvedValue({ folders: structuredClone(folderTree), root_document_count: 2 })
  api.documents.mockResolvedValue({ results: [{ ...documentRow }], count: 1 })
  api.upload.mockResolvedValue({}); api.update.mockResolvedValue({}); api.remove.mockResolvedValue({})
  api.createFolder.mockResolvedValue({ id: 7, name: '新文件夹', parent_id: null, version: 1 })
  api.updateFolder.mockResolvedValue({ id: 5, name: '新名称', parent_id: null, version: 3 })
  api.deleteFolder.mockResolvedValue({ id: 5, state: 'DELETED' })
  api.renameDocument.mockResolvedValue({ ...documentRow, title: '新标题' })
  api.moveDocument.mockResolvedValue({ ...documentRow, folder_id: 6, folder_name: '2026' })
  adminApi.auditLogs.mockResolvedValue({
    count: 2,
    results: [
      { id: 'a1', occurred_at: '2026-12-18T08:00:00Z', actor_type: 'ADMIN', actor_label: 'admin', action: 'CYBER_FOLDER_CREATED', object_type: 'cyber_folder', object_id: '5', result: 'SUCCESS', detail: { name: '法律法规' } },
      { id: 'a2', occurred_at: '2026-12-18T08:01:00Z', actor_type: 'ADMIN', actor_label: 'admin', action: 'CYBER_DOCUMENT_RENAMED', object_type: 'cyber_document', object_id: '3', result: 'SUCCESS', detail: { title: '条例汇编' } }
    ]
  })
  adminApi.systemConfig.mockResolvedValue({ value: 24 })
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

it('scopes retrieval to a document and opens the exact hit in a paginated chunk list', async () => {
  const hit = { ...documentRow, active: true, chunk_no: 4, text: '管理条款', locator: '正文' }
  api.retrieve.mockResolvedValue({ results: [hit], elapsed_ms: 15 })
  api.document.mockResolvedValue(hit)
  api.chunks.mockResolvedValue({ results: [hit], count: 7 })
  await ready(Knowledge)
  await rowAction('检索测试')
  await wrapper.find('form').trigger('submit')
  await flushPromises()
  expect(api.retrieve).toHaveBeenCalledWith({ kind: 'GENERAL', document_id: 3, q: '条例汇编' })
  await button('定位切片 5').trigger('click')
  await flushPromises()
  expect(api.chunks).toHaveBeenCalledWith(3, { revision: 2, page: 2, page_size: 3 })
  docButton('下一组').click()
  await flushPromises()
  expect(api.chunks).toHaveBeenLastCalledWith(3, { revision: 2, page: 3, page_size: 3 })
})

it('copies across libraries with the source version and a paused copy notice', async () => {
  await ready(Knowledge)
  await rowAction('复制到')
  setInput('select[aria-label="目标知识库"]', 'CASE')
  document.querySelector('select[aria-label="目标知识库"]').dispatchEvent(new Event('change'))
  await flushPromises()
  docButton('确认复制到').click()
  await flushPromises()
  expect(api.bulk).toHaveBeenCalledWith({ action: 'copy', kind: 'CASE', folder_id: null, items: [{ id: 3, version: 3 }] })
  expect(wrapper.text()).toContain('副本已暂停检索')
})

it('restores a trashed document to the original location', async () => {
  await ready(Knowledge)
  api.documents.mockResolvedValue({ results: [{ ...documentRow, state: 'TRASHED' }], count: 1 })
  await button('回收站').trigger('click')
  await flushPromises()
  expect(api.documents).toHaveBeenLastCalledWith(expect.objectContaining({ trash: 1 }))
  await rowAction('恢复')
  docButton('确认恢复').click()
  await flushPromises()
  expect(api.bulk).toHaveBeenCalledWith({ action: 'restore', items: [{ id: 3, version: 3 }] })
})

it.each([['QUEUED', '取消处理', 'cancel'], ['FAILED', '重新解析', 'retry']])('manages %s ingestion', async (state, label, action) => {
  vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
  api.tasks.mockResolvedValue({ results: [{ ...documentRow, state, job_state: state }], count: 1 })
  await ready(Knowledge)
  await button('处理任务').trigger('click')
  await flushPromises()
  await rowAction(label)
  expect(api.bulk).toHaveBeenCalledWith({ action, items: [{ id: 3, version: 3 }] })
})
async function ready(component, props = {}) {
  wrapper = mount(component, { props, global: { plugins: [ElementPlus] }, attachTo: document.body })
  await flushPromises()
}
const button = text => wrapper.findAll('button').find(item => item.text().includes(text))
function docButton(text) { return [...document.querySelectorAll('button')].find(item => item.textContent.includes(text)) }
function setInput(selector, value) {
  const el = document.querySelector(selector)
  expect(el, selector).toBeTruthy()
  el.value = value
  el.dispatchEvent(new Event('input', { bubbles: true }))
  el.dispatchEvent(new Event('change', { bubbles: true }))
  return el
}
async function submitDialog(testId) {
  const trigger = document.querySelector(`[data-testid="${testId}"]`)
  expect(trigger, testId).toBeTruthy()
  trigger.closest('form').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
  await flushPromises()
}
async function chooseFile(name = '通知.pdf') {
  const input = wrapper.find('input[type=file]')
  Object.defineProperty(input.element, 'files', { value: [new File(['%PDF-'], name, { type: 'application/pdf' })], configurable: true })
  await input.trigger('change')
}
async function clickTreeNode(name) {
  for (const icon of document.querySelectorAll('.el-tree-node__expand-icon:not(.is-leaf)')) {
    if (!icon.classList.contains('expanded')) {
      icon.click()
      await flushPromises()
    }
  }
  const node = [...document.querySelectorAll('.el-tree-node__content')].find(item => item.textContent.includes(name) && item.querySelector('.kb-node')?.title===name && item.closest('.el-tree-node').parentElement.closest('.el-tree-node'))
  expect(node, name).toBeTruthy()
  node.click()
  await flushPromises()
}

it('renders the folder tree, filters documents by folder and keeps empty state', async () => {
  await ready(Knowledge)
  expect(api.folders).toHaveBeenCalledTimes(1)
  expect(api.documents).toHaveBeenCalledWith({ page: 1, page_size: 20, order:'updated' })
  expect(wrapper.text()).toContain('法律法规')
  expect(wrapper.text()).toContain('2026')
  expect(wrapper.text()).toContain('根目录（未分类）')
  expect(wrapper.text()).toContain('全部资料')
  await clickTreeNode('法律法规')
  expect(api.documents).toHaveBeenLastCalledWith({ page: 1, page_size: 20, order:'updated',kind:'GENERAL',folder_id: 5 })
  expect(wrapper.text()).toContain('重命名文件夹')
  expect(wrapper.text()).toContain('删除文件夹')
  api.documents.mockResolvedValue({ results: [], count: 0 })
  await clickTreeNode('2026')
  expect(api.documents).toHaveBeenLastCalledWith({ page: 1, page_size: 20, order:'updated',kind:'GENERAL',folder_id: 6 })
  expect(wrapper.text()).toContain('暂无资料')
  expect(wrapper.text()).toContain('2026')
})

it('searches titles within the selected folder and shows no-match state', async () => {
  await ready(Knowledge)
  await clickTreeNode('法律法规')
  await wrapper.find('[aria-label="搜索标题"]').setValue('条例')
  await wrapper.find('.cyber-doc-search').trigger('submit')
  await flushPromises()
  expect(api.documents).toHaveBeenLastCalledWith({ page: 1, page_size: 20, order:'updated', kind:'GENERAL',folder_id: 5, q: '条例',body:1,deep:1 })
  api.documents.mockResolvedValue({ results: [], count: 0 })
  await wrapper.find('[aria-label="搜索标题"]').setValue('不存在')
  await wrapper.find('.cyber-doc-search').trigger('submit')
  await flushPromises()
  expect(wrapper.text()).toContain('未找到匹配的资料')
  expect(wrapper.text()).toContain('法律法规')
  await button('清除搜索').trigger('click')
  await flushPromises()
  expect(api.documents).toHaveBeenLastCalledWith({ page: 1, page_size: 20, order:'updated',kind:'GENERAL',folder_id: 5 })
})

it('creates a folder in a selected parent and validates a blank name', async () => {
  await ready(Knowledge)
  await button('新建文件夹').trigger('click')
  await flushPromises()
  expect(document.querySelector('[aria-label="文件夹名称"]')).toBeTruthy()
  await submitDialog('folder-dialog-submit')
  expect(wrapper.find('[role=alert]').text()).toContain('请填写文件夹名称')
  expect(api.createFolder).not.toHaveBeenCalled()
  setInput('[aria-label="文件夹名称"]', '2026子目录')
  setInput('[aria-label="所属位置"]', '5')
  await flushPromises()
  api.createFolder.mockResolvedValue({ id: 7, name: '2026子目录', parent_id: 5, version: 1 })
  await submitDialog('folder-dialog-submit')
  expect(api.createFolder).toHaveBeenCalledWith({ name: '2026子目录', parent_id: 5, scope:'' })
  expect(api.folders.mock.calls.length).toBeGreaterThanOrEqual(2)
})

it('renames, moves and deletes a selected folder with confirmation and error feedback', async () => {
  const confirm = vi.spyOn(ElMessageBox, 'confirm').mockRejectedValueOnce('cancel').mockResolvedValueOnce('confirm')
  await ready(Knowledge)
  await clickTreeNode('法律法规')
  await button('重命名文件夹').trigger('click')
  await flushPromises()
  expect(document.querySelector('[aria-label="文件夹名称"]').value).toBe('法律法规')
  setInput('[aria-label="文件夹名称"]', '新名称')
  await submitDialog('folder-dialog-submit')
  expect(api.updateFolder).toHaveBeenCalledWith(5, { expected_version: 2, name: '新名称' })

  api.updateFolder.mockRejectedValueOnce(new Error('同一位置已存在同名文件夹'))
  await button('重命名文件夹').trigger('click')
  await flushPromises()
  setInput('[aria-label="文件夹名称"]', '重复名称')
  await submitDialog('folder-dialog-submit')
  expect(wrapper.find('[role=alert]').text()).toBe('同一位置已存在同名文件夹')

  await button('移动文件夹').trigger('click')
  await flushPromises()
  await submitDialog('folder-dialog-submit')
  expect(api.updateFolder).toHaveBeenLastCalledWith(5, { expected_version: 2, parent_id: null })

  await button('删除文件夹').trigger('click')
  await flushPromises()
  expect(api.deleteFolder).not.toHaveBeenCalled()
  await button('删除文件夹').trigger('click')
  await flushPromises()
  expect(confirm).toHaveBeenCalledTimes(2)
  expect(api.deleteFolder).toHaveBeenCalledWith(5, { expected_version: 2 })
  expect(api.documents).toHaveBeenLastCalledWith({ page: 1, page_size: 20, order:'updated',kind:'GENERAL',folder_id:'root' })
})

it('uploads and edits documents with the selected folder', async () => {
  await ready(Knowledge)
  await openUpload()
  await wrapper.find('[aria-label="所属文件夹"]').setValue('5')
  await chooseFile('通知.pdf')
  await uploadDialog().trigger('submit')
  await flushPromises()
  const uploadForm = api.upload.mock.calls[0][0]
  expect(uploadForm.get('folder_id')).toBe('5')
  expect(uploadForm.get('title')).toBe('通知')

  expect(api.update).not.toHaveBeenCalled()
  await rowAction('编辑资料')
  expect(wrapper.find('[aria-label="所属文件夹"]').element.value).toBe('5')
  await wrapper.find('[aria-label="所属文件夹"]').setValue('')
  await wrapper.find('[aria-label="资料标题"]').setValue('条例汇编（改）')
  await uploadDialog().trigger('submit')
  await flushPromises()
  const [id, editForm] = api.update.mock.calls[0]
  expect(id).toBe(3)
  expect(editForm.get('folder_id')).toBe('')
  expect(editForm.get('expected_revision')).toBe('2')
  expect(editForm.get('title')).toBe('条例汇编（改）')
})

it('renames and moves documents with expected_version and shows conflicts', async () => {
  await ready(Knowledge)
  await rowAction('重命名')
  await flushPromises()
  expect(document.querySelector('[aria-label="资料新标题"]').value).toBe('条例汇编')
  setInput('[aria-label="资料新标题"]', '新标题')
  await submitDialog('document-dialog-submit')
  expect(api.renameDocument).toHaveBeenCalledWith(3, { title: '新标题', expected_version: 3 })

  api.renameDocument.mockRejectedValueOnce(new Error('版本已变化，请刷新后重试'))
  await rowAction('重命名')
  await flushPromises()
  setInput('[aria-label="资料新标题"]', '过期标题')
  await submitDialog('document-dialog-submit')
  expect(wrapper.find('[role=alert]').text()).toBe('版本已变化，请刷新后重试')

  await rowAction('移动到')
  await flushPromises()
  setInput('[aria-label="目标位置"]', '6')
  await flushPromises()
  docButton('确认移动到').click()
  await flushPromises()
  expect(api.bulk).toHaveBeenCalledWith({ action:'move',items:[{id:3,version:3}],kind:'GENERAL',folder_id:6 })
})

it('admin audit page shows the detail column with object names', async () => {
  await ready(AuditAdmin, { section: 'logs' })
  expect(adminApi.auditLogs).toHaveBeenCalledTimes(1)
  expect(wrapper.text()).toContain('详情')
  expect(wrapper.text()).toContain('法律法规')
  expect(wrapper.text()).toContain('条例汇编')
  expect(wrapper.text()).toContain('CYBER_FOLDER_CREATED')
})

it('exposes folder helpers and keeps frontend/backend api contract aligned', () => {
  const flat = flattenFolders(folderTree)
  expect(flat.map(item => [item.id, item.depth, item.name])).toEqual([[5, 0, '法律法规'], [6, 1, '2026']])
  expect(folderOptions(folderTree)[0]).toEqual({ id: null, label: '根目录/未分类' })
  expect(folderOptions(folderTree).map(item => item.id)).toEqual([null, 5, 6])
  expect(detailSummary({ name: '法律法规' })).toBe('法律法规')
  expect(detailSummary({ title: '条例汇编' })).toBe('条例汇编')
  expect(detailSummary(null)).toBe('')

  const apiSource = readFileSync('src/shared/api.js', 'utf8')
  for (const snippet of [
    "folders: () => adminHttp.get('/admin/cyber/folders')",
    "createFolder: (data) => adminHttp.post('/admin/cyber/folders', data)",
    'updateFolder: (id, data) => adminHttp.patch(`/admin/cyber/folders/${id}`, data)',
    'deleteFolder: (id, params) => adminHttp.delete(`/admin/cyber/folders/${id}`, { params })',
    'renameDocument: (id, data) => adminHttp.post(`/admin/cyber/documents/${id}/rename`, data)',
    'moveDocument: (id, data) => adminHttp.post(`/admin/cyber/documents/${id}/move`, data)',
    'remove: (id, params) => adminHttp.delete(`/admin/cyber/documents/${id}`, { params })'
  ]) {
    expect(apiSource).toContain(snippet)
  }
  const urls = readFileSync('../backend/apps/cyber/urls.py', 'utf8')
  for (const route of [
    'admin/cyber/folders',
    'admin/cyber/folders/<int:folder_id>',
    'admin/cyber/documents/<int:document_id>/rename',
    'admin/cyber/documents/<int:document_id>/move'
  ]) {
    expect(urls).toContain(route)
  }
})
