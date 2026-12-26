<template>
  <div class="page">
    <PageHead :title="isLogs ? '审计日志' : '系统配置'" />
    <div v-if="!isLogs" class="card settings-narrow">
      <h2>审计日志保留策略</h2>
      <p class="muted" v-if="savedRetention !== null">当前保留 {{ savedRetention }} 个月</p>
      <p role="alert" v-if="configFailed">读取配置失败 <el-button @click="loadConfig">重试</el-button></p>
      <div class="row">
        <span>审计日志保留期限（月，≥6）</span>
        <el-input v-model="retention" aria-label="保留月数" style="max-width: 120px" />
        <el-button type="primary" :loading="saving" :disabled="savedRetention === null" @click="saveRetention">保存</el-button>
      </div>
    </div>
    <AdminListPanel v-if="isLogs" label="审计日志" :loading="loading" :error="listError" @retry="load">
      <template #filters>
        <el-input v-model="filters.action" placeholder="动作" style="max-width: 180px" @change="resetAndLoad" />
        <el-input v-model="filters.object_type" placeholder="对象类型" style="max-width: 180px" @change="resetAndLoad" />
      </template>
      <el-table v-records="920" :cell-style="recordCell" :cell-class-name="recordField"
                :data="logs" size="small" empty-text="暂无审计日志">
        <el-table-column class-name="data-number" label="时间" width="180">
          <template #default="{ row }">{{ datetime(row.occurred_at) }}</template>
        </el-table-column>
        <el-table-column label="主体" width="90">
          <template #default="{ row }">{{ textOf(AUDIT_ACTOR_TEXT, row.actor_type) }}</template>
        </el-table-column>
        <el-table-column prop="action" label="动作" min-width="170" />
        <el-table-column prop="object_type" label="对象" min-width="120" />
        <el-table-column class-name="data-number" prop="object_id" label="对象 ID" width="110" />
        <el-table-column label="结果" width="90">
          <template #default="{ row }">{{ textOf(AUDIT_RESULT_TEXT, row.result) }}</template>
        </el-table-column>
        <el-table-column label="详情" min-width="180">
          <template #default="{ row }"><details v-if="row.detail" class="audit-detail">
              <summary>{{ detailSummary(row.detail).slice(0, 24) || '详情' }}</summary>
              <pre>{{ detailSummary(row.detail) }}</pre>
            </details><span v-else>—</span></template>
        </el-table-column>
      </el-table>
      <template #pagination>
        <PagerBar :total="total" :page="page" :page-size="pageSize"
                  @change="gotoPage" @update:page-size="changePageSize" />
      </template>
    </AdminListPanel>
  </div>
</template>

<script setup>
import { vRecords, recordCell, recordField } from './components/recordLayout'
import AdminListPanel from './components/AdminListPanel.vue'
import { useAdminList } from './components/useAdminList'
import PageHead from '@/shared/PageHead.vue'
import PagerBar from '@/shared/PagerBar.vue'
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { admin } from '@/shared/api'
import { datetime, errorText } from '@/shared/format'
import { textOf } from '@/shared/labels'
import { AUDIT_ACTOR_TEXT, AUDIT_RESULT_TEXT } from '@/shared/adminText'
import { detailSummary } from './cyberAdmin'

// 分区由路由 props 决定（MOD-126 / IFC-324）：config 系统配置 / logs 审计日志
const props = defineProps({ section: { type: String, default: 'config' } })
const isLogs = computed(() => props.section === 'logs')
const retention = ref('')
const savedRetention = ref(null)
const configFailed = ref(false)
const saving = ref(false)
const filters = reactive({ action: '', object_type: '' })
const {
  items: logs, total, page, pageSize, loading, listError, load, resetAndLoad, gotoPage, changePageSize
} = useAdminList({
  fetch: params => admin.auditLogs(params),
  filters: computed(() => ({
    action: filters.action || undefined,
    object_type: filters.object_type || undefined
  }))
})

async function loadConfig() {
  savedRetention.value = null
  configFailed.value = false
  try {
    const data = await admin.systemConfig('audit.retention_months')
    savedRetention.value = retention.value = data.value ?? data
  } catch (e) {
    configFailed.value = true
  }
}

async function saveRetention() {
  if (saving.value || savedRetention.value === null) return
  const months = Number(retention.value)
  if (!Number.isInteger(months) || months < 6) return ElMessage.warning('保留期限至少为 6 个整月')
  saving.value = true
  try {
    await admin.updateSystemConfig('audit.retention_months', months)
    savedRetention.value = months
    ElMessage.success('已保存')
  } catch (e) {
    ElMessage.error(errorText(e))
  } finally { saving.value = false }
}

// 兄弟路由复用同一实例：切换分区时只请求该分区所需数据
function enterSection() {
  if (isLogs.value) load()
  else loadConfig()
}

watch(() => props.section, enterSection)
onMounted(enterSection)
</script>
