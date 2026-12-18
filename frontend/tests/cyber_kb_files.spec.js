import { readFileSync } from 'node:fs'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import ElementPlus, { ElMessageBox } from 'element-plus'
import Knowledge from '../src/admin/Cyber.vue'
import AuditAdmin from '../src/admin/AdminAudit.vue'
import { flattenFolders, folderOptions, detailSummary } from '../src/admin/cyberAdmin'

const api = vi.hoisted(() => ({
  documents: vi.fn(), upload: vi.fn(), update: vi.fn(), remove: vi.fn(),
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
  const node = [...document.querySelectorAll('.el-tree-node__content')].find(item => item.textContent.includes(name))
  expect(node, name).toBeTruthy()
  node.click()
  await flushPromises()
}

it('renders the folder tree, filters documents by folder and keeps empty state', async () => {
  await ready(Knowledge)
  expect(api.folders).toHaveBeenCalledTimes(1)
  expect(api.documents).toHaveBeenCalledWith({ page: 1, page_size: 20, folder_id: 'root' })
  expect(wrapper.text()).toContain('法律法规')
  expect(wrapper.text()).toContain('2026')
  expect(wrapper.text()).toContain('根目录（未分类）')
  expect(wrapper.text()).toContain('全部资料')
  await clickTreeNode('法律法规')
  expect(api.documents).toHaveBeenLastCalledWith({ page: 1, page_size: 20, folder_id: 5 })
  expect(wrapper.text()).toContain('重命名文件夹')
  expect(wrapper.text()).toContain('删除文件夹')
  api.documents.mockResolvedValue({ results: [], count: 0 })
  await clickTreeNode('2026')
  expect(api.documents).toHaveBeenLastCalledWith({ page: 1, page_size: 20, folder_id: 6 })
  expect(wrapper.text()).toContain('暂无资料')
  expect(wrapper.text()).toContain('2026')
})

it('searches titles within the selected folder and shows no-match state', async () => {
  await ready(Knowledge)
  await clickTreeNode('法律法规')
  await wrapper.find('[aria-label="搜索标题"]').setValue('条例')
  await wrapper.find('.cyber-doc-search').trigger('submit')
  await flushPromises()
  expect(api.documents).toHaveBeenLastCalledWith({ page: 1, page_size: 20, folder_id: 5, q: '条例' })
  api.documents.mockResolvedValue({ results: [], count: 0 })
  await wrapper.find('[aria-label="搜索标题"]').setValue('不存在')
  await wrapper.find('.cyber-doc-search').trigger('submit')
  await flushPromises()
  expect(wrapper.text()).toContain('未找到匹配的资料')
  expect(wrapper.text()).toContain('法律法规')
  await button('清除搜索').trigger('click')
  await flushPromises()
  expect(api.documents).toHaveBeenLastCalledWith({ page: 1, page_size: 20, folder_id: 5 })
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
  expect(api.createFolder).toHaveBeenCalledWith({ name: '2026子目录', parent_id: 5 })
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
  expect(api.documents).toHaveBeenLastCalledWith({ page: 1, page_size: 20, folder_id: 'root' })
})

it('uploads and edits documents with the selected folder', async () => {
  await ready(Knowledge)
  await wrapper.find('[aria-label="所属文件夹"]').setValue('5')
  await chooseFile('通知.pdf')
  await wrapper.find('form').trigger('submit')
  await flushPromises()
  const uploadForm = api.upload.mock.calls[0][0]
  expect(uploadForm.get('folder_id')).toBe('5')
  expect(uploadForm.get('title')).toBe('通知')

  expect(api.update).not.toHaveBeenCalled()
  await button('编辑资料').trigger('click')
  expect(wrapper.find('[aria-label="所属文件夹"]').element.value).toBe('5')
  await wrapper.find('[aria-label="所属文件夹"]').setValue('')
  await wrapper.find('[aria-label="资料标题"]').setValue('条例汇编（改）')
  await wrapper.find('form').trigger('submit')
  await flushPromises()
  const [id, editForm] = api.update.mock.calls[0]
  expect(id).toBe(3)
  expect(editForm.get('folder_id')).toBe('')
  expect(editForm.get('expected_revision')).toBe('2')
  expect(editForm.get('title')).toBe('条例汇编（改）')
})

it('renames and moves documents with expected_version and shows conflicts', async () => {
  await ready(Knowledge)
  await button('重命名').trigger('click')
  await flushPromises()
  expect(document.querySelector('[aria-label="资料新标题"]').value).toBe('条例汇编')
  setInput('[aria-label="资料新标题"]', '新标题')
  await submitDialog('document-dialog-submit')
  expect(api.renameDocument).toHaveBeenCalledWith(3, { title: '新标题', expected_version: 3 })

  api.renameDocument.mockRejectedValueOnce(new Error('版本已变化，请刷新后重试'))
  await button('重命名').trigger('click')
  await flushPromises()
  setInput('[aria-label="资料新标题"]', '过期标题')
  await submitDialog('document-dialog-submit')
  expect(wrapper.find('[role=alert]').text()).toBe('版本已变化，请刷新后重试')

  await button('移动到').trigger('click')
  await flushPromises()
  setInput('[aria-label="目标位置"]', '6')
  await flushPromises()
  await submitDialog('document-dialog-submit')
  expect(api.moveDocument).toHaveBeenCalledWith(3, { folder_id: 6, expected_version: 3 })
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
