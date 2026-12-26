<template>
  <div class="page">
    <PageHead title="产权申诉审核" />
    <AdminListPanel label="产权申诉" :loading="loading" :error="listError" @retry="load">
      <template #filters>
        <div class="appeal-tabs" role="group" aria-label="申诉状态">
          <button v-for="option in options" :key="option.value" type="button" :aria-pressed="status === option.value"
                  @click="status = option.value; resetAndLoad()">{{ option.label }}</button>
        </div>
      </template>
      <el-table v-records="880" :cell-style="recordCell" :cell-class-name="recordField" :data="items" size="small" empty-text="暂无申诉" class="appeal-table">
        <el-table-column label="申诉编码" width="100">
          <template #default="{ row }"><span class="mono">#{{ row.id }}</span></template>
        </el-table-column>
        <el-table-column label="申请人" width="230">
          <template #default="{ row }">
            <div class="applicant">
              <img :src="avatarOf(row.applicant)" :alt="row.applicant?.nickname || '申请人头像'" class="avatar" />
              <div class="applicant-text">
                <span class="applicant-name">{{ row.applicant?.nickname || '未设置' }}</span>
                <span class="muted">{{ row.applicant?.account_no || row.applicant?.id }}</span>
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="专有部分" min-width="180">
          <template #default="{ row }">{{ row.unit?.specific_part || row.unit_id }}</template>
        </el-table-column>
        <el-table-column label="申诉时间" width="160">
          <template #default="{ row }">{{ formatDateTime(row.submitted_at) }}</template>
        </el-table-column>
        <el-table-column label="状态" width="110">
          <template #default="{ row }"><AdminStatusTag :tone="appealTone[row.status]">{{ statusLabel('appeal', row.status) }}</AdminStatusTag></template>
        </el-table-column>
        <el-table-column label="操作" width="100" align="right">
          <template #default="{ row }">
            <el-button :type="row.status === 'PENDING' ? 'primary' : 'default'" @click="review = row">
              {{ row.status === 'PENDING' ? '审核' : '查看' }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      <template #pagination>
        <PagerBar :total="total" :page="page" :page-size="pageSize" sizable
                  @change="gotoPage" @update:page-size="changePageSize" />
      </template>
    </AdminListPanel>
    <AppealReview v-model="review" @decided="load" />
  </div>
</template>

<script setup>
import AdminListPanel from './components/AdminListPanel.vue'
import { useAdminList } from './components/useAdminList'
import PageHead from '@/shared/PageHead.vue'
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import AppealReview from './components/AppealReview.vue'
import { admin } from '@/shared/api'
import PagerBar from '@/shared/PagerBar.vue'
import { formatDateTime } from '@/shared/format'
import { statusLabel } from '@/shared/labels'
import AdminStatusTag from './components/AdminStatusTag.vue'
import avatarDefault from '@/assets/avatar-default.svg'
import { vRecords, recordCell, recordField, appealTone } from './components/recordLayout'

const options = [
  { value: 'PENDING', label: '待审核' }, { value: 'APPROVED', label: '已通过' },
  { value: 'REJECTED', label: '已驳回' }, { value: 'CLOSED', label: '已关闭（申请人已注销）' },
  { value: '', label: '全部' }
]
const review = ref(null)
const status = ref('PENDING')
const filters = computed(() => (status.value ? { status: status.value } : {}))
const {
  items, total, page, pageSize, loading, listError, load, resetAndLoad, gotoPage, changePageSize
} = useAdminList({
  fetch: (params) => admin.appeals(params), filters
})

// REQ-FUNC-286：管理端带令牌取头像，失败或无头像回退内置默认头像
const avatarUrls = reactive({})
const loadingAvatars = new Set()
const avatarId = (url) => {
  const match = /\/attachments\/([^/]+)\/download/.exec(url || '')
  return match ? match[1] : ''
}
const avatarOf = (applicant) => {
  const id = avatarId(applicant?.avatar_url)
  return (id && avatarUrls[id]) || avatarDefault
}

async function loadAvatars(rows) {
  for (const item of rows) {
    const id = avatarId(item.applicant?.avatar_url)
    if (!id || avatarUrls[id] !== undefined || loadingAvatars.has(id)) continue
    loadingAvatars.add(id)
    try {
      const blob = await admin.downloadAttachment(id)
      avatarUrls[id] = URL.createObjectURL(blob)
    } catch (e) {
      avatarUrls[id] = ''
    } finally {
      loadingAvatars.delete(id)
    }
  }
}

watch(items, (rows) => { loadAvatars(rows) })
onBeforeUnmount(() => {
  for (const url of Object.values(avatarUrls)) if (url) URL.revokeObjectURL(url)
})

onMounted(load)
</script>

<style scoped>
.appeal-table :deep(.cell) { padding: 6px 10px; }
.applicant { display: flex; align-items: center; gap: 8px; min-width: 0; }
.avatar { width: 32px; height: 32px; border-radius: 50%; object-fit: cover; flex: none; }
.applicant-text { display: flex; flex-direction: column; min-width: 0; }
.applicant-name { font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.appeal-tabs { display: flex; gap: 6px; flex-wrap: wrap }
.appeal-tabs button { cursor: pointer; padding: 9px 12px; border: var(--admin-border); color: var(--text); background: var(--surface); border-radius: var(--admin-control); font: inherit }
.appeal-tabs button[aria-pressed=true] { background: var(--admin-tint); color: var(--accent-text); border-color: var(--accent); }
</style>
