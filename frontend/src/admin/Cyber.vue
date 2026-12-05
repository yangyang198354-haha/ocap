<template>
  <section class="card"><h1>赛博知识与问答审计</h1><p role="status">{{ message }}</p>
    <input v-model="title" placeholder="资料标题" aria-label="标题"><select v-model="kind"><option value="GENERAL">小区资料</option><option value="CASE">案件材料</option><option value="LAW">法律法规</option></select>
    <input v-model="sourceDate" type="date" aria-label="资料日期"><input type="file" accept=".docx,.pdf,.png,.jpg,.jpeg" @change="file = $event.target.files[0]">
    <el-button @click="save(editing)">{{ editing ? '保存修改' : '新增资料' }}</el-button><el-button v-if="editing" @click="editing = null">取消编辑</el-button><el-button @click="load">刷新处理状态</el-button>
    <article v-for="row in documents" :key="row.id"><h2>{{ row.title }}</h2><p>版本{{ row.revision }} · {{ labels[row.kind] }} · {{ labels[row.state] || row.state }} {{ row.error_code === 'OCR_PARTIAL' ? '部分图片文字未能识别，解析不完整，请核对原文' : row.error_code }}</p>
      <el-button @click="edit(row)">编辑资料</el-button><el-button @click="remove(row)">删除</el-button>
    </article>
    <el-button :disabled="docPage === 1" @click="docPage--; load()">上一页资料</el-button><span>第{{ docPage }}页 · 共{{ docCount }}份</span><el-button :disabled="docPage * 20 >= docCount" @click="docPage++; load()">下一页资料</el-button>
    <h2>问答记录（服务端发送尝试，接收及阅读未确认）</h2>
    <input v-model="filterUser" type="number" min="1" placeholder="用户编号"><select v-model="filterState"><option value="">所有状态</option><option v-for="value in ['QUEUED','RUNNING','COMPLETE','FAILED','CANCELLED','DISCONNECTED']" :key="value" :value="value">{{ labels[value] }}</option></select><el-button @click="auditPage = 1; load()">筛选记录</el-button>
    <article v-for="row in audits" :key="row.id"><p>用户{{ row.user_id }} · 会话{{ row.id }} · {{ labels[row.state] }}</p><p>原始问题：{{ row.question }}</p>
      <p>传输：{{ row.delivery_state === 'ATTEMPTED_COMPLETE' ? '已尝试发送结束标记，接收未确认' : row.delivery_state === 'INTERRUPTED' ? '已中断或取消' : '发送尚未完成或未确认' }}。{{ row.delivery_notice }}</p>
      <pre style="white-space: pre-wrap">{{ row.sent_events.filter(event => event.type === 'delta').map(event => event.payload.text).join('') }}</pre>
      <p>疑似推断：{{ labels[row.risk.state] }} {{ row.risk.type }} {{ row.risk.evidence }} {{ row.risk.reason }}</p><p>复核：{{ labels[row.risk.review_result] || '未复核' }} {{ row.risk.review_note }}</p>
      <input v-model="notes[row.id]" maxlength="1000" placeholder="复核说明"><el-button v-for="result in ['CONFIRMED','FALSE_POSITIVE','UNCERTAIN']" :key="result" @click="review(row, result)">{{ labels[result] }}</el-button>
    </article>
    <el-button :disabled="auditPage === 1" @click="auditPage--; load()">上一页记录</el-button><span>第{{ auditPage }}页 · 共{{ auditCount }}条</span><el-button :disabled="auditPage * 20 >= auditCount" @click="auditPage++; load()">下一页记录</el-button>
  </section>
</template>
<script setup>
import { ref, onMounted } from 'vue'
import { cyberApi } from '@/shared/api'
const title = ref(''), kind = ref('GENERAL'), sourceDate = ref(''), file = ref(null), documents = ref([]), audits = ref([]), notes = ref({}), message = ref('')
const editing = ref(null), docPage = ref(1), auditPage = ref(1), docCount = ref(0), auditCount = ref(0), filterUser = ref(''), filterState = ref('')
const labels = { GENERAL: '小区资料', CASE: '案件材料', LAW: '法律法规', QUEUED: '排队中', RUNNING: '处理中', COMPLETE: '已生成', READY: '可检索', FAILED: '失败', CANCELLED: '已取消', DISCONNECTED: '传输中断', DELETE_PENDING: '待完成删除', DELETED: '已删除', SUSPECTED: '疑似风险（推断）', NO_SIGNAL: '未发现信号（推断）', CONFIRMED: '确认疑似记录', FALSE_POSITIVE: '纠正为误报', UNCERTAIN: '无法确认' }
function edit(row) { editing.value = row; title.value = row.title; kind.value = row.kind; sourceDate.value = row.source_date || ''; file.value = null }
async function load() { try { const docs = await cyberApi.documents({ page: docPage.value, page_size: 20 }); documents.value = docs.results; docCount.value = docs.count; const records = await cyberApi.audits({ page: auditPage.value, page_size: 20, user_id: filterUser.value || undefined, state: filterState.value || undefined }); audits.value = records.results; auditCount.value = records.count } catch (error) { message.value = error.message } }
async function save(row) { try { const form = new FormData(); form.append('title', title.value); form.append('kind', kind.value); form.append('source_date', sourceDate.value); if (file.value) form.append('file', file.value); if (row) { form.append('expected_revision', row.revision); await cyberApi.update(row.id, form) } else await cyberApi.upload(form); message.value = '已排队，等待解析索引'; await load() } catch (error) { message.value = error.message } }
async function remove(row) { try { await cyberApi.remove(row.id); await load() } catch (error) { message.value = error.message } }
async function review(row, result) { try { await cyberApi.review(row.id, { result, note: notes.value[row.id] || '' }); await load() } catch (error) { message.value = error.message } }
onMounted(load)
</script>
<style scoped>
.card { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }
h1, h2, article, pre, p { width: 100%; overflow-wrap: anywhere; }
article { padding: 16px 0; border-bottom-width: 1px; border-bottom-style: solid; border-bottom-color: var(--el-border-color); }
input, select { max-width: 100%; padding: 10px; border-width: 1px; border-style: solid; border-color: var(--el-border-color); border-radius: var(--el-border-radius-base); background: var(--el-fill-color-blank); color: var(--el-text-color-primary); }
</style>
