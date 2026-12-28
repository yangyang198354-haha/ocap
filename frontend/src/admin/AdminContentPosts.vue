<template>
  <div class="page">
    <PageHead title="信息公开">
      <el-button @click="openCategories">分类管理</el-button>
      <el-button type="primary" @click="create">新建内容</el-button>
    </PageHead>
    <el-dialog v-model="managing" title="信息公开分类" width="min(520px,94vw)">
      <p class="muted">分类按此顺序显示。改名会同步更新已有文章和修订稿。停用或删除仅隐藏入口，原文章仍可在全部中查阅。</p>
      <div v-for="(item, index) in categories" :key="index" class="toolbar">
        <el-input v-model="item.name" maxlength="16" :disabled="saving" style="width: 160px" placeholder="分类名" />
        <el-switch v-model="item.enabled" active-text="启用" />
        <el-button text :disabled="!index" @click="moveUp(index)">上移</el-button>
        <el-button text type="danger" @click="categories.splice(index, 1)">删除</el-button>
      </div>
      <el-button :disabled="categories.length >= 20" @click="categories.push({ name: '', enabled: true })">添加分类</el-button>
      <template #footer>
        <el-button @click="managing = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="saveCategories">保存</el-button>
      </template>
    </el-dialog>
    <div class="card business-panel">
      <div class="toolbar">
        <el-select v-model="status" placeholder="全部状态" clearable style="width: 140px" @change="gotoPage(1)">
          <el-option label="草稿" value="DRAFT" />
          <el-option label="已发布" value="PUBLISHED" />
          <el-option label="已下线" value="OFFLINE" />
        </el-select>
        <el-input v-model="q" placeholder="搜索标题" style="width: 220px" clearable @change="gotoPage(1)" />
      </div>
      <el-table v-records="1080" :cell-style="recordCell" :cell-class-name="recordField"
                :data="items" border empty-text="暂无内容">
        <el-table-column label="封面" width="128">
          <template #default="{ row }">
            <CoverImage v-if="row.publication?.cover_thumbnail_url || row.publication?.cover_url"
                        :src="row.publication.cover_thumbnail_url || row.publication.cover_url"
                        :crop="row.publication.cover_thumbnail_url ? undefined : row.publication.cover_crop"
                        :alt="row.title + '的封面'" loading="lazy" />
            <span v-else class="muted">无封面</span>
          </template>
        </el-table-column>
        <el-table-column prop="title" label="标题" min-width="220" />
        <el-table-column prop="status" label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.status === 'PUBLISHED' ? 'success' : 'info'">{{ statusText(row.status) }}</el-tag>
            <div v-if="row.has_revision" class="muted">有修订稿</div>
          </template>
        </el-table-column>
        <el-table-column label="发布时间" width="180">
          <template #default="{ row }">{{ formatDateTime(row.published_at) }}</template>
        </el-table-column>
        <el-table-column label="更新时间" width="180">
          <template #default="{ row }">{{ formatDateTime(row.updated_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="260">
          <template #default="{ row }">
            <el-button size="small" type="primary" @click="$router.push(`/admin/content/posts/${row.id}`)">编辑与发布</el-button>
            <el-button v-if="row.status === 'PUBLISHED'" size="small" @click="offline(row)">下线</el-button>
            <el-button size="small" type="danger" @click="remove(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <PagerBar :total="count" :page="page" :page-size="pageSize" @change="gotoPage" @update:page-size="changePageSize" />
    </div>
  </div>
</template>

<script setup>
import { vRecords, recordCell, recordField } from './components/recordLayout'
import PageHead from '@/shared/PageHead.vue'
import CoverImage from '@/shared/CoverImage.vue'
import PagerBar from '@/shared/PagerBar.vue'
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { admin } from '@/shared/api'
import { formatDateTime } from '@/shared/format'

const router = useRouter()
const items = ref([])
const managing = ref(false)
const categories = ref([])
const saving = ref(false)
async function openCategories() {
  const data = await admin.contentCategories()
  categories.value = data.categories.map(item => ({ ...item, original_name: item.name }))
  managing.value = true
}
function moveUp(index) {
  const [row] = categories.value.splice(index, 1)
  categories.value.splice(index - 1, 0, row)
}
async function saveCategories() {
  saving.value = true
  try {
    await admin.saveContentCategories(categories.value.map(item => ({ ...item, name: item.name.trim() })))
    managing.value = false
    ElMessage.success('分类已更新')
  } catch (error) {
    ElMessage.error(error.message || '分类保存失败，请重试')
    return
  } finally { saving.value = false }
  await load()
}
const status = ref(router?.currentRoute?.value?.query?.status === 'PUBLISHED' ? 'PUBLISHED' : '')
const q = ref('')
const page = ref(1)
const count = ref(0)
const pageSize = ref(20)
let loadVersion = 0

function statusText(value) {
  return { DRAFT: '草稿', PUBLISHED: '已发布', OFFLINE: '已下线' }[value] || value
}
async function load() {
  const version = ++loadVersion
  const data = await admin.contentPosts({ status: status.value || undefined, q: q.value || undefined, page: page.value, page_size: pageSize.value })
  if (version !== loadVersion) return
  const total = data.count || 0
  const lastPage = Math.max(1, Math.ceil(total / pageSize.value))
  if (page.value > lastPage) return gotoPage(lastPage)
  items.value = data.results || []
  count.value = total
}
function gotoPage(nextPage) {
  page.value = nextPage
  return load()
}
function changePageSize(nextSize) {
  pageSize.value = nextSize
  page.value = 1
  return load()
}
async function create() {
  const post = await admin.createContentPost({ title: '未命名内容', doc: { type: 'doc', content: [] } })
  router.push(`/admin/content/posts/${post.id}`)
}
async function offline(row) {
  await admin.offlineContentPost(row.id)
  ElMessage.success('已下线')
  await load()
}
async function remove(row) {
  try {
    await ElMessageBox.confirm(`确认删除「${row.title}」？`, '删除确认', { type: 'warning', confirmButtonText: '确认删除', confirmButtonClass: 'button-confirm-danger' })
  } catch { return }
  await admin.deleteContentPost(row.id)
  ElMessage.success('已删除')
  await load()
}
onMounted(load)
</script>
