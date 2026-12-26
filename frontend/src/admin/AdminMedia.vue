<template>
  <div class="page">
    <PageHead title="素材库">
      <el-upload :show-file-list="false" :auto-upload="false" :on-change="upload" :disabled="uploading">
        <el-button type="primary" :loading="uploading">{{ uploading ? '处理并上传中' : '上传素材' }}</el-button>
      </el-upload>
    </PageHead>
    <div class="card toolbar">
      <el-checkbox v-model="preserveOriginal" :disabled="uploading">保留原图（文字、公告截图建议勾选）</el-checkbox>
      <el-select v-model="mediaType" placeholder="全部类型" clearable style="width: 140px" @change="load(resetAndLoad)">
        <el-option label="图片" value="IMAGE" />
        <el-option label="视频" value="VIDEO" />
      </el-select>
      <el-select v-model="source" placeholder="全部来源" clearable style="width: 160px" @change="load(resetAndLoad)">
        <el-option label="上传" value="UPLOAD" />
        <el-option label="AI 生成" value="AI_GENERATED" />
      </el-select>
    </div>
    <div v-if="loadError" class="row" role="alert">
      {{ loadError }}
      <el-button link type="primary" @click="load()">重试</el-button>
    </div>
    <el-empty v-else-if="!loading && !items.length" description="素材库为空" />
    <div v-else v-loading="loading" class="media-grid" :aria-busy="loading">
      <div v-for="item in items" :key="item.id" class="media-card">
        <button type="button" class="media-preview" :aria-label="'预览' + item.title" @click="preview = item">
          <img v-if="item.media_type === 'IMAGE'" :src="item.url" alt="" loading="lazy" />
          <span v-else class="video-placeholder">▶　预览视频</span>
        </button>
        <div class="media-title">{{ item.title }}</div>
        <div class="row">
          <el-button size="small" @click="rename(item)">重命名</el-button>
          <el-button size="small" type="danger" @click="remove(item)">删除</el-button>
        </div>
      </div>
    </div>
    <el-dialog :model-value="!!preview" :title="preview?.title || '素材预览'" width="min(840px, 94vw)" @close="preview = null">
      <img v-if="preview?.media_type === 'IMAGE'" class="media-large" :src="preview.url" :alt="preview.title" />
      <video v-else-if="preview" class="media-large" :src="preview.url" controls preload="metadata" />
    </el-dialog>
    <PagerBar panel :total="total" :page="page" :page-size="pageSize"
              @change="load(() => goto($event))" @update:page-size="load(() => setPageSize($event))" />
  </div>
</template>

<script setup>
import PageHead from '@/shared/PageHead.vue'
import PagerBar from '@/shared/PagerBar.vue'
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { admin } from '@/shared/api'
import { usePaging } from '@/shared/usePaging'

const preview = ref(null)
const mediaType = ref('')
const source = ref('')
const preserveOriginal = ref(false)
const uploading = ref(false)
const loadError = ref('')
const filters = computed(() => ({
  media_type: mediaType.value || undefined,
  source: source.value || undefined
}))
const { items, total, page, pageSize, loading, reload, goto, resetAndLoad, setPageSize } = usePaging({
  fetch: admin.mediaList, filters, pageSize: 100
})

async function load(request = reload) {
  loadError.value = ''
  try {
    await request()
    const lastPage = Math.max(1, Math.ceil(total.value / pageSize.value))
    if (!loading.value && page.value > lastPage) await goto(lastPage)
  } catch (error) {
    loadError.value = error.message || '素材加载失败'
  }
}
async function upload(file) {
  if (uploading.value) return
  uploading.value = true
  try {
    await admin.uploadMedia(file.raw, file.name, { preserveOriginal: preserveOriginal.value })
    ElMessage.success('已上传')
    await load(resetAndLoad)
  } catch (err) {
    ElMessage.error(err.message || '上传失败')
  } finally {
    uploading.value = false
  }
}
async function rename(item) {
  try {
    const { value } = await ElMessageBox.prompt('新名称', '重命名', { inputValue: item.title })
    await admin.renameMedia(item.id, value)
    await load()
  } catch { /* cancelled */ }
}
async function remove(item) {
  try {
    await ElMessageBox.confirm(`确认删除「${item.title}」？`, '删除确认', { type: 'warning', confirmButtonText: '确认删除', confirmButtonClass: 'button-confirm-danger' })
  } catch { return }
  try {
    await admin.deleteMedia(item.id)
    ElMessage.success('已删除')
    await load()
  } catch (err) {
    const posts = err.details?.posts || []
    ElMessage.error(posts.length ? `素材正在使用：${posts.map((p) => p.title).join('、')}` : err.message)
  }
}
onMounted(load)
</script>

<style scoped>
.media-preview { display: block; width: 100%; cursor: zoom-in; padding: 0; border: var(--border-none); background: transparent; color: var(--text); border-radius: var(--admin-control); overflow: hidden }
.media-large { display: block; width: 100%; max-height: 70vh; object-fit: contain }
.media-card { background: var(--admin-panel); }
.media-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: 12px; }
.media-card { border: var(--admin-border); border-radius: 8px; padding: 8px; }
.media-card img { width: 100%; height: 120px; object-fit: cover; }
.video-placeholder { height: 120px; display: flex; align-items: center; justify-content: center; background: var(--glass); }
.media-title { font-size: 13px; margin: 6px 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
</style>
