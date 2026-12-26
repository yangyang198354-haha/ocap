<template>
  <div class="page">
    <PageHead :title="isRegistered ? '注册用户' : '管理员账号'">
      <el-button v-if="!isRegistered" type="primary" @click="showCreate = true">新建管理员</el-button>
    </PageHead>
    <div v-if="!isRegistered" class="card">
      <el-table v-records="480" :cell-style="recordCell" :cell-class-name="recordField"
                :data="admins" size="small">
        <el-table-column prop="id" label="ID" width="70" />
        <el-table-column prop="username" label="账号" min-width="160" />
        <el-table-column label="启用" width="90">
          <template #default="{ row }"><el-tag :type="row.is_active ? 'success' : 'info'">{{ yesNo(row.is_active) }}</el-tag></template>
        </el-table-column>
        <el-table-column label="操作" width="160">
          <template #default="{ row }">
            <el-button size="small" @click="reset(row)">重置密码</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <div v-if="isRegistered" class="card">
      <el-input v-model="keyword" clearable aria-label="搜索注册用户" placeholder="昵称 / 手机号 / 账号 / 实名" style="max-width: 260px" @change="resetAndLoad" />
      <el-table v-records="990" :cell-style="recordCell" :cell-class-name="recordField"
                :data="users" size="small" style="margin-top: 10px">
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="account_no" label="账号" min-width="130" />
        <el-table-column prop="phone" label="手机号" width="125" />
        <el-table-column prop="nickname" label="昵称" min-width="100" />
        <el-table-column label="状态" width="90">
          <template #default="{ row }"><el-tag>{{ statusLabel('account', row.status) }}</el-tag></template>
        </el-table-column>
        <el-table-column prop="identity_label" label="身份" width="95" />
        <el-table-column label="认证" width="125">
          <template #default="{ row }">
            {{ row.certified_units > 0 ? `已认证（${row.certified_units} 套）` : '未认证' }}
          </template>
        </el-table-column>
        <el-table-column label="实名" min-width="110">
          <template #default="{ row }">
            {{ row.real_names?.length ? row.real_names.join('、') : '—' }}
          </template>
        </el-table-column>
        <el-table-column label="上次登录" width="155">
          <template #default="{ row }">{{ formatDateTime(row.last_login_at) || '从未登录' }}</template>
        </el-table-column>
      </el-table>
      <PagerBar :total="total" :page="page" :page-size="pageSize" @change="gotoPage" @update:page-size="setPageSize" />
    </div>

    <AdminFormDialog v-if="!isRegistered" v-model="showCreate" title="新建管理员"
                     :saving="creating" :error="createError" @submit="createAdmin" @closed="resetCreate">
      <el-form-item label="账号">
        <el-input v-model="createForm.username" placeholder="账号" autocomplete="off" />
      </el-form-item>
      <el-form-item label="初始密码">
        <el-input v-model="createForm.password" type="password" placeholder="初始密码"
                  autocomplete="new-password" show-password />
      </el-form-item>
    </AdminFormDialog>
  </div>
</template>

<script setup>
import { vRecords, recordCell, recordField } from './components/recordLayout'
import AdminFormDialog from './components/AdminFormDialog.vue'
import PageHead from '@/shared/PageHead.vue'
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { admin } from '@/shared/api'
import PagerBar from '@/shared/PagerBar.vue'
import { errorText, formatDateTime } from '@/shared/format'
import { statusLabel, yesNo } from '@/shared/labels'
import { usePaging } from '@/shared/usePaging'

// 分区由路由 props 决定（MOD-126 / IFC-324）：admins 管理员账号 / registered 注册用户
const props = defineProps({ section: { type: String, default: 'admins' } })
const isRegistered = computed(() => props.section === 'registered')
const admins = ref([])
const keyword = ref('')
const showCreate = ref(false)
const creating = ref(false)
const createError = ref('')
const createForm = reactive({ username: '', password: '' })
// 搜索关键词在翻页时保持不变（REQ-FUNC-152）
const filters = computed(() => ({ q: keyword.value || undefined }))
const { items: users, total, page, pageSize, reload, goto, setPageSize, resetAndLoad: pagingReset } = usePaging({
  fetch: (params) => admin.users(params), filters
})

async function load() {
  try {
    if (isRegistered.value) {
      await reload()
    } else {
      const adminData = await admin.admins()
      admins.value = adminData.results || adminData || []
    }
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

async function resetAndLoad() {
  try {
    await pagingReset()
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

async function gotoPage(n) {
  try {
    await goto(n)
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

function resetCreate() {
  createError.value = ''
  createForm.username = ''
  createForm.password = ''
}

async function createAdmin() {
  if (creating.value) return
  creating.value = true
  createError.value = ''
  try {
    await admin.createAdmin({ ...createForm })
    showCreate.value = false
    ElMessage.success('已创建')
    load()
  } catch (e) {
    createError.value = errorText(e)
  } finally {
    creating.value = false
  }
}

async function reset(row) {
  try {
    const { value } = await ElMessageBox.prompt('输入新密码', `重置 ${row.username} 的密码`, { inputType: 'password' })
    await admin.resetPassword(row.id, value)
    ElMessage.success('已重置')
  } catch (e) {
    if (e !== 'cancel') ElMessage.error(errorText(e))
  }
}

// 兄弟路由复用同一实例：切换分区时只请求该分区所需数据
watch(() => props.section, () => {
  showCreate.value = false
  resetCreate()
  load()
})
onMounted(load)
</script>
