<template>
  <div class="page cyber-admin">
    <header class="cyber-admin-head">
      <div><span class="cyber-eyebrow">赛博 · 知识空间</span><h1>知识库管理</h1><p>维护小区资料、案件材料与法律法规，为赛博问答提供依据。</p></div>
      <el-button :loading="loading" :disabled="saving || folderBusy" @click="loadAll">刷新处理状态</el-button>
    </header>
    <p v-if="message" class="cyber-feedback" role="status">{{ message }}</p>
    <p v-if="error" class="cyber-error" role="alert">{{ error }}</p>
    <section class="cyber-panel" aria-labelledby="upload-heading">
      <div class="cyber-panel-head"><div><h2 id="upload-heading">{{ editing ? '编辑资料' : '上传资料' }}</h2><p>{{ editing ? '可修改资料信息、所属文件夹，或替换原文件并重新解析。' : '支持 DOCX、PDF、PNG、JPG / JPEG；案件材料支持 PDF、Word（DOCX）。' }}</p></div><el-tag v-if="editing">版本 {{ editing.revision }}</el-tag></div>
      <form class="knowledge-upload" @submit.prevent="save">
        <label class="upload-drop" :class="{ 'is-dragging': dragging }" @dragover.prevent="dragging = !saving" @dragleave.prevent="dragging = false" @drop.prevent="drop">
          <span class="upload-symbol" aria-hidden="true">↑</span><strong>{{ file ? file.name : '拖拽文件到这里，或点击选择' }}</strong>
          <span>{{ file ? formatSize(file.size) : editing ? '不选择文件将保留原文件' : '选择文件后填写信息，确认上传入库' }}</span>
          <input ref="fileInput" type="file" :accept="kind === 'CASE' ? '.pdf,.docx' : '.docx,.pdf,.png,.jpg,.jpeg'" :disabled="saving" aria-label="选择资料文件" @change="choose($event.target.files?.[0])">
        </label>
        <div class="knowledge-fields">
          <label>资料标题<input v-model="title" maxlength="200" required :disabled="saving" placeholder="填写便于检索的资料名称" aria-label="资料标题"></label>
          <div class="cyber-field-row">
            <label>资料分类<select v-model="kind" :disabled="saving" aria-label="资料分类"><option v-for="(label, value) in kindLabels" :key="value" :value="value">{{ label }}</option></select></label>
            <label>所属文件夹<select v-model="folderIdForm" :disabled="saving" aria-label="所属文件夹"><option v-for="item in folderSelectOptions" :key="item.id ?? 'root'" :value="item.id ?? ''">{{ item.label }}</option></select></label>
          </div>
          <p class="cyber-muted">资料日期自动记录为上传当天，无需手动填写。上传后自动排队解析，状态变为“可检索”后可用于问答。</p>
          <div class="cyber-actions"><el-button type="primary" native-type="submit" :loading="saving" data-testid="save-document">{{ editing ? '保存修改' : '确认上传' }}</el-button><el-button v-if="editing || file" :disabled="saving" @click="reset">{{ editing ? '取消编辑' : '清空选择' }}</el-button></div>
        </div>
      </form>
    </section>

    <section class="cyber-panel knowledge-workspace" aria-labelledby="folders-heading">
      <aside class="knowledge-tree" aria-labelledby="folders-heading">
        <div class="knowledge-tree-head">
          <div><h2 id="folders-heading">文件结构</h2><p>按文件夹整理资料，点击文件夹查看其中内容。</p></div>
          <el-button size="small" :disabled="saving || folderBusy || documentBusy" aria-label="新建文件夹" @click="openCreateFolder()">新建文件夹</el-button>
        </div>
        <div class="knowledge-tree-roots">
          <button type="button" class="tree-root-item" :class="{ 'is-active': folderSelection === 'root' }" @click="selectRoot">根目录（未分类）<span class="knowledge-tree-count">{{ rootDocumentCount }}</span></button>
          <button type="button" class="tree-root-item" :class="{ 'is-active': folderSelection === 'all' }" @click="selectAll">全部资料</button>
        </div>
        <el-tree
          v-if="folders.length"
          ref="treeRef"
          :data="folders"
          node-key="id"
          highlight-current
          :expand-on-click-node="false"
          :props="{ label: 'name', children: 'children' }"
          class="knowledge-tree-list"
          aria-label="知识库文件夹树"
          @node-click="selectFolderNode"
        >
          <template #default="{ data }">
            <span class="knowledge-tree-node"><span class="knowledge-tree-name">{{ data.name }}</span><span class="knowledge-tree-count">{{ data.document_count }}</span></span>
          </template>
        </el-tree>
        <p v-else class="cyber-muted knowledge-tree-empty">暂无文件夹</p>
        <p v-if="selectedFolder" class="cyber-muted knowledge-tree-hint">可展开文件夹查看子文件夹。当前选中：{{ selectedFolder.name }}</p>
        <div v-if="selectedFolder" class="knowledge-folder-actions">
          <div class="cyber-actions">
            <el-button size="small" :disabled="folderBusy || documentBusy" @click="openCreateFolder(selectedFolder.id)">新建子文件夹</el-button>
            <el-button size="small" :disabled="folderBusy || documentBusy" @click="openRenameFolder(selectedFolder)">重命名文件夹</el-button>
            <el-button size="small" :disabled="folderBusy || documentBusy" @click="openMoveFolder(selectedFolder)">移动文件夹</el-button>
            <el-button size="small" type="danger" :disabled="folderBusy || documentBusy" @click="removeFolder(selectedFolder)">删除文件夹</el-button>
          </div>
          <p class="cyber-muted">{{ selectedFolder.document_count ? '该文件夹非空时需先移走或删除其中内容再删除文件夹。' : '当前文件夹为空，可删除或继续整理。' }}</p>
        </div>
      </aside>

      <div class="knowledge-docs">
        <div class="cyber-panel-head"><div><h2 id="documents-heading">资料列表 <span class="cyber-count">{{ count }}</span></h2><p>{{ locationLabel }}：查看处理状态，编辑、重命名、移动或移除资料。</p></div></div>
        <form class="cyber-doc-search" @submit.prevent="search">
          <label>按标题搜索<input v-model="keyword" maxlength="200" :disabled="loading" aria-label="搜索标题" placeholder="输入资料标题关键字"></label>
          <div class="cyber-actions"><el-button type="primary" native-type="submit" :disabled="loading">搜索</el-button><el-button :disabled="loading || !appliedKeyword" @click="clearSearch">清除搜索</el-button></div>
        </form>
        <el-table v-records="1020" :cell-style="recordCell" :cell-class-name="recordField"
                :data="documents" v-loading="loading" row-key="id" class="cyber-table" :empty-text="emptyText" aria-label="知识库资料列表">
          <el-table-column prop="title" label="资料标题" min-width="220" show-overflow-tooltip />
          <el-table-column label="分类" width="120"><template #default="{ row }">{{ kindLabels[row.kind] || row.kind }}</template></el-table-column>
          <el-table-column label="资料日期" width="140"><template #default="{ row }">{{ row.source_date || '未填写' }}</template></el-table-column>
          <el-table-column label="版本" width="80"><template #default="{ row }">v{{ row.revision }}</template></el-table-column>
          <el-table-column label="处理状态" min-width="160"><template #default="{ row }"><el-tag :type="stateType(row.state)">{{ stateLabels[row.state] || row.state }}</el-tag><p v-if="row.error_code" class="cyber-row-note">{{ row.error_code === 'OCR_PARTIAL' ? '部分文字未识别，请核对原文' : row.error_code }}</p></template></el-table-column>
          <el-table-column label="操作" width="300" fixed="right"><template #default="{ row }"><el-button link type="primary" :disabled="saving || folderBusy || documentBusy || deleting !== null || ['DELETED', 'DELETE_PENDING'].includes(row.state)" @click="edit(row)">编辑资料</el-button><el-button link type="primary" :disabled="saving || folderBusy || documentBusy || deleting !== null || ['DELETED', 'DELETE_PENDING'].includes(row.state)" @click="openRenameDocument(row)">重命名</el-button><el-button link type="primary" :disabled="saving || folderBusy || documentBusy || deleting !== null || ['DELETED', 'DELETE_PENDING'].includes(row.state)" @click="openMoveDocument(row)">移动到</el-button><el-button link type="danger" :disabled="saving || folderBusy || documentBusy || deleting !== null || ['DELETED', 'DELETE_PENDING'].includes(row.state)" @click="remove(row)">删除</el-button></template></el-table-column>
        </el-table>
        <PagerBar :total="count" :page="page" :page-size="pageSize" @change="go" @update:page-size="changePageSize" />
      </div>
    </section>

    <el-dialog v-model="folderDialog.visible" :title="folderDialog.heading" width="440px" :close-on-click-modal="false" class="cyber-kb-dialog">
      <form class="knowledge-dialog-form" @submit.prevent="submitFolderDialog">
        <label v-if="folderDialog.mode !== 'move'">文件夹名称<input v-model="folderDialog.name" maxlength="200" :disabled="folderBusy" aria-label="文件夹名称" placeholder="请输入文件夹名称"></label>
        <label v-if="folderDialog.mode !== 'rename'">所属位置<select v-model="folderDialog.parentId" :disabled="folderBusy" aria-label="所属位置"><option value="">根目录</option><option v-for="item in folderDialogOptions" :key="item.id" :value="item.id">{{ item.label }}</option></select></label>
        <p v-if="folderDialog.mode === 'move'" class="cyber-muted">移动文件夹“{{ folderDialog.folder?.name }}”到新的位置。</p>
        <div class="cyber-actions"><el-button type="primary" native-type="submit" :loading="folderBusy" data-testid="folder-dialog-submit">{{ folderDialog.confirmText }}</el-button><el-button :disabled="folderBusy" @click="folderDialog.visible = false">取消</el-button></div>
      </form>
    </el-dialog>

    <el-dialog v-model="documentDialog.visible" :title="documentDialog.heading" width="440px" :close-on-click-modal="false" class="cyber-kb-dialog">
      <form class="knowledge-dialog-form" @submit.prevent="submitDocumentDialog">
        <label v-if="documentDialog.mode === 'rename'">资料新标题<input v-model="documentDialog.newTitle" maxlength="200" :disabled="documentBusy" aria-label="资料新标题" placeholder="请输入新的资料标题"></label>
        <template v-else>
          <p class="cyber-muted">资料“{{ documentDialog.row?.title }}”将移动到所选位置。</p>
          <label>目标位置<select v-model="documentDialog.folderId" :disabled="documentBusy" aria-label="目标位置"><option value="">根目录</option><option v-for="item in documentMoveOptions" :key="item.id" :value="item.id">{{ item.label }}</option></select></label>
        </template>
        <div class="cyber-actions"><el-button type="primary" native-type="submit" :loading="documentBusy" data-testid="document-dialog-submit">{{ documentDialog.confirmText }}</el-button><el-button :disabled="documentBusy" @click="documentDialog.visible = false">取消</el-button></div>
      </form>
    </el-dialog>
  </div>
</template>
<script setup>
import { vRecords, recordCell, recordField } from './components/recordLayout'
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { ElMessageBox } from 'element-plus'
import { cyberApi } from '@/shared/api'
import PagerBar from '@/shared/PagerBar.vue'
import { kindLabels, stateLabels, stateType, flattenFolders, folderOptions, findFolder } from './cyberAdmin'
const documents = ref([]), count = ref(0), page = ref(1), pageSize = ref(20), loading = ref(false), saving = ref(false), deleting = ref(null)
const title = ref(''), kind = ref('GENERAL'), file = ref(null), fileInput = ref(null), editing = ref(null), dragging = ref(false), message = ref(''), error = ref('')
const folderIdForm = ref('')
const folders = ref([]), rootDocumentCount = ref(0), folderSelection = ref('root'), keyword = ref(''), appliedKeyword = ref('')
const treeRef = ref(null), folderBusy = ref(false), documentBusy = ref(false)
const folderDialog = reactive({ visible: false, mode: 'create', folder: null, name: '', parentId: '', heading: '', confirmText: '确认' })
const documentDialog = reactive({ visible: false, mode: 'rename', row: null, newTitle: '', folderId: '', heading: '', confirmText: '保存' })
let generation = 0, folderGeneration = 0
onBeforeUnmount(() => { generation++; folderGeneration++ })
const formatSize = size => size < 1024 * 1024 ? `${(size / 1024).toFixed(1)} KB` : `${(size / 1024 / 1024).toFixed(1)} MB`
const selectedFolder = computed(() => typeof folderSelection.value === 'number' ? findFolder(folders.value, folderSelection.value) : null)
const folderSelectOptions = computed(() => folderOptions(folders.value))
const folderDialogOptions = computed(() => flattenFolders(folders.value).filter(item => !folderDialog.folder || item.id !== folderDialog.folder.id))
const documentMoveOptions = computed(() => flattenFolders(folders.value))
const locationLabel = computed(() => folderSelection.value === 'all' ? '全部资料' : selectedFolder.value ? `文件夹：${selectedFolder.value.name}` : '根目录/未分类')
const emptyText = computed(() => appliedKeyword.value ? '未找到匹配的资料' : '暂无资料，请先上传文件')
async function loadFolders() {
  const current = ++folderGeneration
  try {
    const data = await cyberApi.folders()
    if (current !== folderGeneration) return
    folders.value = data?.folders || []
    rootDocumentCount.value = data?.root_document_count ?? 0
  } catch (reason) {
    if (current === folderGeneration) error.value = reason.message
  }
}
async function load() {
  const current = ++generation; loading.value = true; error.value = ''
  try {
    const params = { page: page.value, page_size: pageSize.value }
    if (folderSelection.value === 'root') params.folder_id = 'root'
    else if (typeof folderSelection.value === 'number') params.folder_id = folderSelection.value
    if (appliedKeyword.value) params.q = appliedKeyword.value
    const data = await cyberApi.documents(params)
    if (current !== generation) return
    documents.value = data.results; count.value = data.count
  }
  catch (reason) { if (current === generation) error.value = reason.message }
  finally { if (current === generation) loading.value = false }
}
async function loadAll() { await Promise.all([loadFolders(), load()]) }
function selectRoot() { folderSelection.value = 'root'; page.value = 1; treeRef.value?.setCurrentKey?.(null); load() }
function selectAll() { folderSelection.value = 'all'; page.value = 1; treeRef.value?.setCurrentKey?.(null); load() }
function selectFolderNode(data) { folderSelection.value = data.id; page.value = 1; load() }
function search() { appliedKeyword.value = keyword.value.trim(); page.value = 1; load() }
function clearSearch() { keyword.value = ''; appliedKeyword.value = ''; page.value = 1; load() }
function go(value) { page.value = value; load() }
function changePageSize(value) { pageSize.value = value; page.value = 1; load() }
function choose(value) { if (saving.value) return; file.value = value || null; if (!title.value && value) title.value = value.name.replace(/\.[^.]+$/, '').slice(0, 200) }
function drop(event) { dragging.value = false; if (saving.value) return; if (event.dataTransfer.files.length > 1) { error.value = '请每次选择一份资料。'; return }; choose(event.dataTransfer.files[0]) }
function reset() { editing.value = null; title.value = ''; kind.value = 'GENERAL'; file.value = null; folderIdForm.value = ''; if (fileInput.value) fileInput.value.value = '' }
function edit(row) { reset(); editing.value = row; title.value = row.title; kind.value = row.kind; folderIdForm.value = row.folder_id ?? ''; fileInput.value?.closest('section')?.scrollIntoView?.({ behavior: 'smooth', block: 'start' }) }
async function save() {
  if (saving.value) return
  error.value = ''; message.value = ''
  if (!title.value.trim() || (!editing.value && !file.value)) { error.value = '请填写资料标题并选择文件。'; return }
  if (file.value && !/\.(docx|pdf|png|jpe?g)$/i.test(file.value.name)) { error.value = '请选择 DOCX、PDF 或 PNG / JPG 图片。'; return }
  if (kind.value === 'CASE' && file.value && !/\.(pdf|docx)$/i.test(file.value.name)) { error.value = '案件材料仅支持 PDF、Word（DOCX）。'; return }
  saving.value = true
  try {
    const data = new FormData(); data.append('title', title.value.trim()); data.append('kind', kind.value)
    data.append('folder_id', folderIdForm.value === '' || folderIdForm.value === null ? '' : String(folderIdForm.value))
    if (file.value) data.append('file', file.value)
    if (editing.value) { data.append('expected_revision', editing.value.revision); await cyberApi.update(editing.value.id, data) } else { await cyberApi.upload(data); page.value = 1 }
    reset(); await loadAll(); message.value = '已排队，等待解析索引。'
  } catch (reason) { error.value = reason.message }
  finally { saving.value = false }
}
async function remove(row) {
  if (deleting.value !== null) return
  deleting.value = row.id
  try { await ElMessageBox.confirm(`删除“${row.title}”及其知识索引？删除后将不再用于问答。`, '删除资料', { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消' }) } catch { deleting.value = null; return }
  error.value = ''; message.value = ''
  try { await cyberApi.remove(row.id, { expected_version: row.version }); if (editing.value?.id === row.id) reset(); if (documents.value.length === 1 && page.value > 1) page.value--; await loadAll(); message.value = '已提交删除。' }
  catch (reason) { error.value = reason.message }
  finally { deleting.value = null }
}
function openCreateFolder(parentId = null) {
  error.value = ''; folderDialog.mode = 'create'; folderDialog.folder = null; folderDialog.name = ''
  const preferred = parentId ?? (typeof folderSelection.value === 'number' ? folderSelection.value : '')
  folderDialog.parentId = preferred ?? ''
  folderDialog.heading = '新建文件夹'; folderDialog.confirmText = '确认创建'; folderDialog.visible = true
}
function openRenameFolder(folder) {
  error.value = ''; folderDialog.mode = 'rename'; folderDialog.folder = folder; folderDialog.name = folder.name
  folderDialog.parentId = folder.parent_id ?? ''; folderDialog.heading = '重命名文件夹'; folderDialog.confirmText = '保存名称'; folderDialog.visible = true
}
function openMoveFolder(folder) {
  error.value = ''; folderDialog.mode = 'move'; folderDialog.folder = folder; folderDialog.name = folder.name
  folderDialog.parentId = folder.parent_id ?? ''; folderDialog.heading = '移动文件夹'; folderDialog.confirmText = '确认移动'; folderDialog.visible = true
}
async function submitFolderDialog() {
  if (folderBusy.value) return
  error.value = ''; message.value = ''
  const parentId = folderDialog.parentId === '' || folderDialog.parentId === null || folderDialog.parentId === undefined ? null : Number(folderDialog.parentId)
  if (folderDialog.mode === 'rename') {
    if (!folderDialog.name.trim()) { error.value = '请填写文件夹名称。'; return }
    folderBusy.value = true
    try { await cyberApi.updateFolder(folderDialog.folder.id, { expected_version: folderDialog.folder.version, name: folderDialog.name.trim() }); folderDialog.visible = false; await loadAll(); message.value = '文件夹已重命名。' }
    catch (reason) { error.value = reason.message }
    finally { folderBusy.value = false }
    return
  }
  if (folderDialog.mode === 'move') {
    if (parentId === folderDialog.folder.id) { error.value = '不能移动到自身或其子文件夹'; return }
    folderBusy.value = true
    try { await cyberApi.updateFolder(folderDialog.folder.id, { expected_version: folderDialog.folder.version, parent_id: parentId }); folderDialog.visible = false; await loadAll(); message.value = '文件夹已移动。' }
    catch (reason) { error.value = reason.message }
    finally { folderBusy.value = false }
    return
  }
  if (!folderDialog.name.trim()) { error.value = '请填写文件夹名称。'; return }
  folderBusy.value = true
  try {
    const created = await cyberApi.createFolder({ name: folderDialog.name.trim(), parent_id: parentId })
    folderDialog.visible = false; folderSelection.value = created.parent_id ?? 'root'; page.value = 1
    await loadAll(); message.value = '文件夹已创建。'
  } catch (reason) { error.value = reason.message }
  finally { folderBusy.value = false }
}
async function removeFolder(folder) {
  if (folderBusy.value) return
  error.value = ''; message.value = ''
  try { await ElMessageBox.confirm(`删除文件夹“${folder.name}”？仅空文件夹可删除。`, '删除文件夹', { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消' }) } catch { return }
  folderBusy.value = true
  try { await cyberApi.deleteFolder(folder.id, { expected_version: folder.version }); folderSelection.value = 'root'; page.value = 1; await loadAll(); message.value = '文件夹已删除。' }
  catch (reason) { error.value = reason.message }
  finally { folderBusy.value = false }
}
function openRenameDocument(row) { error.value = ''; documentDialog.mode = 'rename'; documentDialog.row = row; documentDialog.newTitle = row.title; documentDialog.folderId = ''; documentDialog.heading = '重命名资料'; documentDialog.confirmText = '保存名称'; documentDialog.visible = true }
function openMoveDocument(row) { error.value = ''; documentDialog.mode = 'move'; documentDialog.row = row; documentDialog.newTitle = ''; documentDialog.folderId = row.folder_id ?? ''; documentDialog.heading = '移动资料'; documentDialog.confirmText = '确认移动'; documentDialog.visible = true }
async function submitDocumentDialog() {
  if (documentBusy.value || !documentDialog.row) return
  const row = documentDialog.row
  error.value = ''; message.value = ''
  if (documentDialog.mode === 'rename') {
    if (!documentDialog.newTitle.trim()) { error.value = '请填写资料标题。'; return }
    documentBusy.value = true
    try { await cyberApi.renameDocument(row.id, { title: documentDialog.newTitle.trim(), expected_version: row.version }); documentDialog.visible = false; await loadAll(); message.value = '资料已重命名。' }
    catch (reason) { error.value = reason.message }
    finally { documentBusy.value = false }
    return
  }
  const target = documentDialog.folderId === '' || documentDialog.folderId === null || documentDialog.folderId === undefined ? null : Number(documentDialog.folderId)
  documentBusy.value = true
  try { await cyberApi.moveDocument(row.id, { folder_id: target, expected_version: row.version }); documentDialog.visible = false; await loadAll(); message.value = '资料已移动。' }
  catch (reason) { error.value = reason.message }
  finally { documentBusy.value = false }
}
onMounted(loadAll)
</script>
<style src="./cyberAdmin.css"></style>
