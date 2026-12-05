<template>
  <div class="page cyber-admin">
    <header class="cyber-admin-head">
      <div><span class="cyber-eyebrow">赛博 · 知识空间</span><h1>知识库管理</h1><p>维护小区资料、案件材料与法律法规，为赛博问答提供依据。</p></div>
      <el-button :loading="loading" :disabled="saving" @click="load">刷新处理状态</el-button>
    </header>
    <p v-if="message" class="cyber-feedback" role="status">{{ message }}</p>
    <p v-if="error" class="cyber-error" role="alert">{{ error }}</p>
    <section class="cyber-panel" aria-labelledby="upload-heading">
      <div class="cyber-panel-head"><div><h2 id="upload-heading">{{ editing ? '编辑资料' : '上传资料' }}</h2><p>{{ editing ? '可修改资料信息，或替换原文件并重新解析。' : '支持 DOCX、PDF、PNG、JPG / JPEG；案件材料仅支持 PDF。' }}</p></div><el-tag v-if="editing">版本 {{ editing.revision }}</el-tag></div>
      <form class="knowledge-upload" @submit.prevent="save">
        <label class="upload-drop" :class="{ 'is-dragging': dragging }" @dragover.prevent="dragging = !saving" @dragleave.prevent="dragging = false" @drop.prevent="drop">
          <span class="upload-symbol" aria-hidden="true">↑</span><strong>{{ file ? file.name : '拖拽文件到这里，或点击选择' }}</strong>
          <span>{{ file ? formatSize(file.size) : editing ? '不选择文件将保留原文件' : '选择文件后填写信息，确认上传入库' }}</span>
          <input ref="fileInput" type="file" :accept="kind === 'CASE' ? '.pdf' : '.docx,.pdf,.png,.jpg,.jpeg'" :disabled="saving" aria-label="选择资料文件" @change="choose($event.target.files?.[0])">
        </label>
        <div class="knowledge-fields">
          <label>资料标题<input v-model="title" maxlength="200" required :disabled="saving" placeholder="填写便于检索的资料名称" aria-label="资料标题"></label>
          <div class="cyber-field-row"><label>资料分类<select v-model="kind" :disabled="saving" aria-label="资料分类"><option v-for="(label, value) in kindLabels" :key="value" :value="value">{{ label }}</option></select></label><label>资料日期<input v-model="sourceDate" type="date" :disabled="saving" aria-label="资料日期"></label></div>
          <p class="cyber-muted">上传后自动排队解析，状态变为“可检索”后可用于问答。</p>
          <div class="cyber-actions"><el-button type="primary" native-type="submit" :loading="saving" data-testid="save-document">{{ editing ? '保存修改' : '确认上传' }}</el-button><el-button v-if="editing || file" :disabled="saving" @click="reset">{{ editing ? '取消编辑' : '清空选择' }}</el-button></div>
        </div>
      </form>
    </section>
    <section class="cyber-panel" aria-labelledby="documents-heading">
      <div class="cyber-panel-head"><div><h2 id="documents-heading">资料列表 <span class="cyber-count">{{ count }}</span></h2><p>查看处理状态，编辑资料信息或移除不再使用的内容。</p></div></div>
      <el-table :data="documents" v-loading="loading" row-key="id" class="cyber-table" empty-text="暂无资料，请先上传文件" aria-label="知识库资料列表">
        <el-table-column prop="title" label="资料标题" min-width="240" show-overflow-tooltip />
        <el-table-column label="分类" width="120"><template #default="{ row }">{{ kindLabels[row.kind] || row.kind }}</template></el-table-column>
        <el-table-column label="资料日期" width="140"><template #default="{ row }">{{ row.source_date || '未填写' }}</template></el-table-column>
        <el-table-column label="版本" width="80"><template #default="{ row }">v{{ row.revision }}</template></el-table-column>
        <el-table-column label="处理状态" min-width="170"><template #default="{ row }"><el-tag :type="stateType(row.state)">{{ stateLabels[row.state] || row.state }}</el-tag><p v-if="row.error_code" class="cyber-row-note">{{ row.error_code === 'OCR_PARTIAL' ? '部分文字未识别，请核对原文' : row.error_code }}</p></template></el-table-column>
        <el-table-column label="操作" width="180" fixed="right"><template #default="{ row }"><el-button link type="primary" :disabled="saving || deleting !== null || ['DELETED', 'DELETE_PENDING'].includes(row.state)" @click="edit(row)">编辑资料</el-button><el-button link type="danger" :disabled="saving || deleting !== null || ['DELETED', 'DELETE_PENDING'].includes(row.state)" @click="remove(row)">删除</el-button></template></el-table-column>
      </el-table>
      <div class="cyber-pagination"><span>第 {{ page }} 页 · 共 {{ count }} 份资料</span><div><el-button :disabled="loading || saving || page <= 1" @click="go(page - 1)">上一页</el-button><el-button :disabled="loading || saving || page * 20 >= count" @click="go(page + 1)">下一页</el-button></div></div>
    </section>
  </div>
</template>
<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { ElMessageBox } from 'element-plus'
import { cyberApi } from '@/shared/api'
import { kindLabels, stateLabels, stateType } from './cyberAdmin'
const documents = ref([]), count = ref(0), page = ref(1), loading = ref(false), saving = ref(false), deleting = ref(null)
const title = ref(''), kind = ref('GENERAL'), sourceDate = ref(''), file = ref(null), fileInput = ref(null), editing = ref(null), dragging = ref(false), message = ref(''), error = ref('')
let generation = 0
onBeforeUnmount(() => generation++)
const formatSize = size => size < 1024 * 1024 ? `${(size / 1024).toFixed(1)} KB` : `${(size / 1024 / 1024).toFixed(1)} MB`
async function load() {
  const current = ++generation; loading.value = true; error.value = ''
  try { const data = await cyberApi.documents({ page: page.value, page_size: 20 }); if (current !== generation) return; documents.value = data.results; count.value = data.count }
  catch (reason) { if (current === generation) error.value = reason.message }
  finally { if (current === generation) loading.value = false }
}
function go(value) { page.value = value; load() }
function choose(value) { if (saving.value) return; file.value = value || null; if (!title.value && value) title.value = value.name.replace(/\.[^.]+$/, '').slice(0, 200) }
function drop(event) { dragging.value = false; if (saving.value) return; if (event.dataTransfer.files.length > 1) { error.value = '请每次选择一份资料。'; return }; choose(event.dataTransfer.files[0]) }
function reset() { editing.value = null; title.value = ''; kind.value = 'GENERAL'; sourceDate.value = ''; file.value = null; if (fileInput.value) fileInput.value.value = '' }
function edit(row) { reset(); editing.value = row; title.value = row.title; kind.value = row.kind; sourceDate.value = row.source_date || ''; fileInput.value?.closest('section')?.scrollIntoView?.({ behavior: 'smooth', block: 'start' }) }
async function save() {
  if (saving.value) return
  error.value = ''; message.value = ''
  if (!title.value.trim() || (!editing.value && !file.value)) { error.value = '请填写资料标题并选择文件。'; return }
  if (file.value && !/\.(docx|pdf|png|jpe?g)$/i.test(file.value.name)) { error.value = '请选择 DOCX、PDF 或 PNG / JPG 图片。'; return }
  if (kind.value === 'CASE' && file.value && !/\.pdf$/i.test(file.value.name)) { error.value = '案件材料仅支持 PDF。'; return }
  saving.value = true
  try {
    const data = new FormData(); data.append('title', title.value.trim()); data.append('kind', kind.value); data.append('source_date', sourceDate.value)
    if (file.value) data.append('file', file.value)
    if (editing.value) { data.append('expected_revision', editing.value.revision); await cyberApi.update(editing.value.id, data) } else { await cyberApi.upload(data); page.value = 1 }
    reset(); await load(); message.value = '已排队，等待解析索引。'
  } catch (reason) { error.value = reason.message }
  finally { saving.value = false }
}
async function remove(row) {
  if (deleting.value !== null) return
  deleting.value = row.id
  try { await ElMessageBox.confirm(`删除“${row.title}”及其知识索引？删除后将不再用于问答。`, '删除资料', { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消' }) } catch { deleting.value = null; return }
  error.value = ''; message.value = ''
  try { await cyberApi.remove(row.id); if (editing.value?.id === row.id) reset(); if (documents.value.length === 1 && page.value > 1) page.value--; await load(); message.value = '已提交删除。' }
  catch (reason) { error.value = reason.message }
  finally { deleting.value = null }
}
onMounted(load)
</script>
<style src="./cyberAdmin.css"></style>
