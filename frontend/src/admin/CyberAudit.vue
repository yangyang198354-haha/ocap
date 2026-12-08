<template>
  <div class="page cyber-admin">
    <header class="cyber-admin-head"><div><span class="cyber-eyebrow">赛博 · 运行记录</span><h1>问答审计</h1><p>按用户和问答状态查看记录，核对风险分析并完成人工复核。</p></div><el-button :loading="loading" @click="load">刷新记录</el-button></header>
    <p v-if="error" class="cyber-error" role="alert">{{ error }}</p>
    <p v-if="message" class="cyber-feedback" role="status">{{ message }}</p>
    <section class="cyber-panel" aria-label="问答审计记录">
      <form class="cyber-filters" @submit.prevent="applyFilters">
        <label>用户编号<input v-model="filterUser" type="number" min="1" step="1" placeholder="所有用户" aria-label="用户编号"></label>
        <label>问答状态<select v-model="filterState" aria-label="问答状态"><option value="">所有状态</option><option v-for="value in states" :key="value" :value="value">{{ stateLabels[value] }}</option></select></label>
        <el-button type="primary" native-type="submit" :disabled="loading">查询</el-button><el-button :disabled="loading" @click="clearFilters">重置</el-button>
      </form>
      <el-table :data="audits" v-loading="loading" row-key="id" class="cyber-table" empty-text="暂无符合条件的问答记录" aria-label="问答审计列表">
        <el-table-column label="用户" width="100"><template #default="{ row }">#{{ row.user_id }}</template></el-table-column>
        <el-table-column label="问题 / 会话" min-width="250"><template #default="{ row }"><p class="cyber-question">{{ row.question }}</p><small class="cyber-session-id">{{ row.id }}</small></template></el-table-column>
        <el-table-column label="问答状态" width="120"><template #default="{ row }"><el-tag :type="stateType(row.state)">{{ stateLabels[row.state] || row.state }}</el-tag></template></el-table-column>
        <el-table-column label="风险分析" min-width="185"><template #default="{ row }"><el-tag :type="row.risk?.state === 'SUSPECTED' ? 'warning' : 'info'">{{ riskLabels[row.risk?.state] || '待分析' }}</el-tag></template></el-table-column>
        <el-table-column label="复核结果" min-width="145"><template #default="{ row }">{{ reviewLabels[row.risk?.review_result] || '未复核' }}</template></el-table-column>
        <el-table-column label="到期时间" min-width="170"><template #default="{ row }">{{ datetime(row.expires_at) }}</template></el-table-column>
        <el-table-column label="操作" width="120" fixed="right"><template #default="{ row }"><el-button link type="primary" @click="open(row)">查看与复核</el-button></template></el-table-column>
      </el-table>
      <PagerBar :total="count" :page="page" :page-size="pageSize" @change="go" @update:page-size="changePageSize" />
    </section>
    <el-dialog v-model="detailOpen" title="问答详情与人工复核" width="min(800px, 94vw)" :close-on-click-modal="!reviewing" :close-on-press-escape="!reviewing" :show-close="!reviewing" class="cyber-audit-dialog" @closed="selected = null">
      <div v-if="selected" class="cyber-admin cyber-audit-detail">
        <p class="cyber-muted">用户 #{{ selected.user_id }} · 会话 {{ selected.id }}</p>
        <section><h3>原始问题</h3><p class="cyber-detail-text">{{ selected.question }}</p></section>
        <section v-if="timingRows(selected).length"><h3>耗时诊断</h3><p class="cyber-muted">均为服务端指标；SQL 不含事务提交耗时，并行项累计耗时可能重叠。</p><ul><li v-for="(trace,index) in timingRows(selected)" :key="index">{{ timingLabels[trace.tool] }} · {{ trace.stage }} · {{ trace.elapsed_ms }} ms<span v-if="trace.hit_count"> · {{ trace.hit_count }} 次</span></li></ul></section>
        <section><h3>运行追踪 · {{ selected.outcome || '处理中' }}</h3><ul><li v-for="(trace, index) in (selected.trace || []).filter(row => !timingLabels[row.tool])" :key="index">{{ trace.stage }} · {{ trace.expert || trace.tool || '协调' }} · {{ trace.hit_count }} 条 · {{ trace.elapsed_ms }} ms · {{ trace.model }} · {{ trace.prompt_version }} · {{ trace.error_code || '正常' }}<span v-for="(metric, metricIndex) in trace.metrics || []" :key="metricIndex"> · cosine {{ metric.cosine }} / coverage {{ metric.coverage }}</span></li></ul></section>
        <section><h3>执行诊断</h3><p>诊断编号：{{ selected.diagnostic_id || selected.id }}</p><p v-if="!selected.process?.available">历史记录缺少过程详情</p><ul><li v-for="(trace,index) in (selected.trace || []).filter(row => row.details?.version === 1)" :key="index">{{ trace.stage }} · {{ trace.details.task_id || '主协调' }} · 尝试 {{ trace.details.attempt }} · {{ trace.details.status }} · {{ trace.details.code || '正常' }} · {{ trace.details.field_path || '' }} · {{ trace.details.output_shape || '' }} · 实体数量 {{ trace.details.entity_count || 0 }}</li></ul></section>
        <section><h3>回答记录</h3><p class="cyber-muted">{{ deliveryLabel(selected.delivery_state) }}。{{ selected.delivery_notice || '仅记录服务端发送尝试，接收及阅读未确认。' }}</p><pre class="cyber-answer">{{ answerText(selected) || '暂无已发送的回答片段' }}</pre></section>
        <section><h3>风险分析 <el-tag :type="selected.risk?.state === 'SUSPECTED' ? 'warning' : 'info'">{{ riskLabels[selected.risk?.state] || '待分析' }}</el-tag></h3><dl class="cyber-risk-fields"><dt>类型</dt><dd>{{ selected.risk?.type || '未标注' }}</dd><dt>依据</dt><dd>{{ selected.risk?.evidence || '暂无' }}</dd><dt>说明</dt><dd>{{ selected.risk?.reason || '暂无' }}</dd></dl><p class="cyber-muted">分析为疑似推断，请结合完整问答进行人工核实。</p></section>
        <section><h3>人工复核</h3><p>当前结果：{{ reviewLabels[selected.risk?.review_result] || '未复核' }}</p><label class="cyber-review-label">复核说明<textarea v-model="reviewNote" maxlength="1000" rows="3" :disabled="reviewing" aria-label="复核说明" placeholder="填写核实依据或纠正原因"></textarea></label><p v-if="detailError" class="cyber-error" role="alert">{{ detailError }}</p><div class="cyber-actions"><el-button v-for="(label, value) in reviewLabels" :key="value" :type="value === 'FALSE_POSITIVE' ? 'primary' : 'default'" :disabled="reviewing || !canReview" @click="review(value)">{{ label }}</el-button></div><p v-if="!canReview" class="cyber-muted">分析结果尚未就绪，暂不能复核。</p></section>
      </div>
    </el-dialog>
  </div>
</template>
<script setup>
import { computed, ref, onMounted, onBeforeUnmount } from 'vue'
import { cyberApi } from '@/shared/api'
import PagerBar from '@/shared/PagerBar.vue'
import { datetime } from '@/shared/format'
import { stateLabels, riskLabels, reviewLabels, stateType, answerText, timingLabels, timingRows } from './cyberAdmin'
const states = ['QUEUED', 'RUNNING', 'COMPLETE', 'FAILED', 'CANCELLED', 'DISCONNECTED']
const audits = ref([]), count = ref(0), page = ref(1), pageSize = ref(20), loading = ref(false), error = ref(''), message = ref('')
const filterUser = ref(''), filterState = ref(''), appliedUser = ref(''), appliedState = ref('')
const selected = ref(null), detailOpen = ref(false), reviewing = ref(false), reviewNote = ref(''), detailError = ref('')
const canReview = computed(() => ['SUSPECTED', 'NO_SIGNAL'].includes(selected.value?.risk?.state))
let generation = 0
onBeforeUnmount(() => generation++)
const deliveryLabel = value => value === 'ATTEMPTED_COMPLETE' ? '已尝试发送结束标记' : value === 'INTERRUPTED' ? '发送已中断或取消' : '发送尚未完成或未确认'
async function load() {
  const current = ++generation; loading.value = true; error.value = ''
  try { const data = await cyberApi.audits({ page: page.value, page_size: pageSize.value, user_id: appliedUser.value || undefined, state: appliedState.value || undefined }); if (current !== generation) return; audits.value = data.results; count.value = data.count }
  catch (reason) { if (current === generation) error.value = reason.message }
  finally { if (current === generation) loading.value = false }
}
function applyFilters() { appliedUser.value = filterUser.value; appliedState.value = filterState.value; page.value = 1; load() }
function clearFilters() { filterUser.value = ''; filterState.value = ''; applyFilters() }
function go(value) { page.value = value; load() }
function changePageSize(value) { pageSize.value = value; page.value = 1; load() }
function open(row) { selected.value = row; reviewNote.value = row.risk?.review_note || ''; detailError.value = ''; detailOpen.value = true }
async function review(result) {
  if (reviewing.value || !canReview.value) return
  const row = selected.value, note = reviewNote.value
  reviewing.value = true; detailError.value = ''; message.value = ''
  try { await cyberApi.review(row.id, { result, note }); row.risk = { ...row.risk, review_result: result, review_note: note }; message.value = '复核结果已保存。'; await load() }
  catch (reason) { detailError.value = reason.message }
  finally { reviewing.value = false }
}
onMounted(load)
</script>
<style src="./cyberAdmin.css"></style>
