<template>
  <div class="page content-editor-page">
    <PageHead title="信息公开 · 编辑内容">
      <el-button @click="$router.push('/admin/content/posts')">返回列表</el-button>
    </PageHead>

    <div class="editor-status" role="status">
      <el-tag>{{ statusLabel }}</el-tag>
      <span>{{ saveState }}</span>
      <span v-if="publishedAt">最近发布 {{ formatDateTime(publishedAt) }}</span>
      <div class="editor-sync">
        <el-button link :disabled="status !== 'PUBLISHED' || busy" @click="openDrafts">同步第三方草稿</el-button>
        <el-button link :disabled="!ready" @click="openHistory">同步记录</el-button>
      </div>
    </div>

    <el-alert v-if="loadError" :title="loadError" type="error" :closable="false" />
    <div v-else class="editor-layout">
      <el-button v-if="compact" class="editor-sidebar-trigger" @click="sidebar?.showModal()">文章设置与 AI</el-button>
      <section class="editor-canvas" aria-label="正文编辑">
        <RichEditor ref="rich" v-model="doc" :media-urls="mediaUrls" :disabled="!ready || saving || publishing"
                    @pick-media="openPicker" @paste-dropped="onPasteDropped">
          <template #title>
            <el-input v-model="title" class="editor-title" aria-label="文章标题" placeholder="请输入标题"
                      maxlength="200" show-word-limit :disabled="!ready || saving || publishing" />
          </template>
        </RichEditor>
        <footer class="editor-footer">
          <span class="muted">正文 {{ bodyCount }} 字</span>
          <div class="editor-footer-actions">
            <el-button :loading="saving" :disabled="!ready || publishing" @click="saveDraft()">
              {{ status === 'PUBLISHED' ? '保存修订稿' : '保存草稿' }}
            </el-button>
            <el-button :disabled="!ready || saving || publishing" @click="preview">预览</el-button>
            <el-button type="primary" :loading="publishing" :disabled="!ready || saving || !canPublish" @click="publish">
              {{ publishLabel }}
            </el-button>
          </div>
        </footer>
      </section>
      <component :is="compact ? 'dialog' : 'aside'" ref="sidebar" class="editor-sidebar" aria-label="编辑辅助">
        <div v-if="compact" class="editor-sidebar-header">
          <strong>编辑辅助</strong>
          <el-button text @click="sidebar?.close()">关闭</el-button>
        </div>
        <details class="side-panel" open>
          <summary>文章设置</summary>
          <div class="side-content">
            <label class="control-label" for="post-author">作者</label>
            <el-input id="post-author" v-model="publication.author" maxlength="64" placeholder="留空使用创建者姓名"
                      :disabled="!ready || saving || publishing" />
            <label class="control-label">文章分类</label>
            <el-select v-model="publication.category" clearable placeholder="未分类" :disabled="!ready || saving || publishing">
              <el-option v-for="name in categories" :key="name" :label="name" :value="name" />
            </el-select>
            <label class="control-label">标签</label>
            <el-input v-model="tagsText" maxlength="200" placeholder="多个标签用逗号分隔，最多 10 个"
                      :disabled="!ready || saving || publishing" />
            <label class="control-label">置顶至（含当日）</label>
            <el-date-picker v-model="publication.pin_until" type="date" value-format="YYYY-MM-DD"
              placeholder="不置顶" :disabled="!ready || saving || publishing" />
            <el-checkbox v-model="publication.featured" :disabled="!ready || saving || publishing">精选文章</el-checkbox>
            <span class="muted">发布后生效。按发布时间展示最多两条置顶和一篇精选，置顶优先。</span>
            <label class="control-label">发布城市</label>
            <span class="muted">发布时根据接入 IP 自动识别城市</span>
            <label class="control-label">封面图片</label>
            <CoverImage v-if="coverUrl" class="post-cover-preview" :src="coverUrl" :crop="publication.cover_crop" alt="文章封面预览" />
            <div class="row">
              <el-button :disabled="!ready || saving || publishing" @click="openPicker('cover')">选择 / 上传封面</el-button>
              <el-button v-if="coverUrl" :disabled="!ready || saving || publishing" @click="recropCover">重新裁剪</el-button>
              <el-button v-if="publication.cover_media_id" :disabled="!ready || saving || publishing" @click="removeCover">移除封面</el-button>
            </div>
            <label class="control-label">文章版式</label>
            <el-select v-model="styleKey" placeholder="版式样式" aria-label="文章版式" :disabled="!ready || saving || publishing">
              <el-option v-for="item in styles" :key="item.key" :label="item.name" :value="item.key" />
            </el-select>
          </div>
        </details>
        <details class="side-panel" open>
          <summary>赛博检索</summary>
          <div class="side-content">
            <div class="row">
              <el-tag :type="searchStateType(searchability?.state)">{{ SEARCH_STATE_TEXT[searchability?.state] || '待检查' }}</el-tag>
              <el-button link :disabled="!ready || saving || publishing" @click="refreshSearchability">刷新</el-button>
            </div>
            <p class="muted">
              已保存正文 {{ searchability?.body_chars || 0 }} 字 · 图片 {{ searchability?.image_count || 0 }} 张（已识别 {{ searchability?.ocr_ready || 0 }}，待识别 {{ searchability?.ocr_pending || 0 }}，失败 {{ searchability?.ocr_failed || 0 }}） · 图片文字 {{ searchability?.ocr_chars || 0 }} 字
            </p>
            <el-alert v-for="reason in searchability?.reasons || []" :key="reason"
                      :title="searchabilityNote({ reasons: [reason] })" type="warning" :closable="false" />
          </div>
        </details>
        <details class="side-panel" open>
          <summary>AI 助手</summary>
          <div class="side-content">
            <label class="control-label">生成模型</label>
            <el-select v-model="llm" placeholder="选择生成模型" aria-label="生成模型">
              <el-option v-for="item in llms" :key="item.service_type"
                         :label="`${item.label}（${item.model}）`" :value="item.service_type" />
            </el-select>
            <el-select v-model="promptTemplate" placeholder="提示词模板" clearable
                       @change="applyTemplate">
              <el-option v-for="item in prompts" :key="item.id" :label="item.name" :value="item.id" />
            </el-select>
            <el-input v-model="prompt" type="textarea" :rows="4" placeholder="输入提示词" />
            <div class="row">
              <el-button type="primary" size="small" :disabled="busy || syncing" @click="generateText">生成文案</el-button>
              <el-button size="small" @click="savePrompt">保存为模板</el-button>
            </div>
            <div class="row">
              <el-input v-model="imagePrompt" size="small" placeholder="配图描述" />
              <el-button size="small" :disabled="busy || syncing" @click="generateImage">配图</el-button>
            </div>
            <div class="row">
              <el-button size="small" :disabled="!ready || busy || saving || publishing" @click="confirmText">确认文案</el-button>
              <el-button size="small" :disabled="busy || !confirmed || dirty" @click="generateVideo">生成视频</el-button>
              <span class="muted">{{ confirmed && !dirty ? '文案已确认' : '生成视频前请确认文案' }}</span>
            </div>
            <el-alert v-if="jobMessage && !syncJob" :title="jobMessage" :type="jobError ? 'error' : 'info'" :closable="false"
                      />
            <div v-if="generatedText" class="generated">
              <div class="generated-text">{{ generatedText }}</div>
              <el-button size="small" type="primary" :disabled="saving || publishing" @click="insertText">放入编辑器</el-button>
            </div>
            <div v-if="generatedImages.length" class="generated-images">
              <div v-for="item in generatedImages" :key="item.id" class="generated-image">
                <video v-if="item.media_type === 'VIDEO'" :src="item.url" controls />
                <img v-else :src="item.url" alt="" />
                <div class="row">
                  <el-button size="small" @click="insertMedia(item.media_type === 'VIDEO' ? 'video' : 'image', item.id, item.url)">插入</el-button>
                  <el-button size="small" @click="saveCandidate(item.id)">存入素材库</el-button>
                </div>
              </div>
            </div>
          </div>
        </details>
      </component>
    </div>

    <MediaPicker ref="picker" :images-only="pickerTarget === 'cover'" @selected="onMedia" />
    <CoverCropper ref="cropper" @selected="applyCover" />

    <el-dialog v-model="previewVisible" title="发布效果预览" width="min(880px, 94vw)">
      <div class="preview-controls">
        <el-radio-group :model-value="previewTarget" @change="loadPreview">
          <el-radio-button value="html">Web 门户</el-radio-button>
          <el-radio-button value="blocks">微信小程序</el-radio-button>
        </el-radio-group>
      </div>
      <el-alert v-if="previewError || previewWarning" :title="previewError || previewWarning"
                :type="previewError ? 'error' : 'warning'" :closable="false" />
      <p v-if="previewLoading" role="status">正在加载预览…</p>
      <article v-else-if="!previewError" class="content-preview-article" :class="{ 'preview-mobile': previewTarget === 'blocks' }">
        <h2>{{ title.trim() || '未命名内容' }}</h2>
        <p v-if="!previewPages.length" class="muted">暂无正文</p>
        <ContentPreviewBlocks v-else-if="previewTarget === 'blocks'" :blocks="previewPages[previewIndex]?.blocks" />
        <div v-else v-html="previewPages[previewIndex]?.html" />
        <nav v-if="previewPages.length > 1" class="preview-controls" aria-label="预览分页">
          <el-button :disabled="previewIndex === 0" @click="previewIndex--">上一页</el-button>
          <span>{{ previewIndex + 1 }} / {{ previewPages.length }}</span>
          <el-button :disabled="previewIndex + 1 >= previewPages.length" @click="previewIndex++">下一页</el-button>
        </nav>
      </article>
    </el-dialog>

    <el-dialog v-model="draftVisible" title="同步第三方草稿" width="min(740px, 94vw)">
      <p>同步版本 {{ formatDateTime(syncVersion) }}，对应当前站内已发布内容。</p>
      <el-alert v-if="dirty || hasRevision" title="当前修订稿尚未发布，本次同步使用线上版本。" type="info" :closable="false" />
      <el-checkbox-group v-model="selectedAccounts" class="platform-options">
        <el-checkbox v-for="item in platforms" :key="item.platform" :value="item.account?.id" :disabled="!item.account">
          {{ item.label }} · {{ item.capability === 'MANUAL_EXPORT' ? '需人工粘贴' : '保存到平台草稿箱' }} ·
          {{ item.account?.display_name || '未配置账户' }}
        </el-checkbox>
      </el-checkbox-group>
      <el-button type="primary" :loading="syncing" :disabled="busy" @click="pushDrafts">开始同步</el-button>
      <p v-if="syncJob && jobMessage" role="status">{{ jobMessage }}</p>
      <el-table v-records="780" :cell-style="recordCell" :cell-class-name="recordField"
                :data="pushResults" border style="margin-top: 12px">
        <el-table-column label="平台" width="120">
          <template #default="{ row }">{{ platformText(row.platform) }}</template>
        </el-table-column>
        <el-table-column label="结果" width="130">
          <template #default="{ row }">{{ pushStatusText(row.status) }}</template>
        </el-table-column>
        <el-table-column label="原因">
          <template #default="{ row }">{{ pushErrorText(row) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="180">
          <template #default="{ row }">
            <el-button v-if="canRetry(row)"
                       link size="small" :disabled="busy || syncing" @click="retry(row)">重试</el-button>
            <el-button v-if="row.mode === 'MANUAL'" size="small" @click="exportPack(row)">内容包</el-button>
            <el-button v-if="row.mode === 'MANUAL'" size="small" @click="copyPack(row)">复制</el-button>
          </template>
        </el-table-column>
      </el-table>
      <div v-for="row in pushResults" :key="`u-${row.id}`">
        <el-tag v-if="row.unsupported?.length" type="warning" style="margin-top: 6px">
          {{ platformText(row.platform) }} 不能保留：{{ row.unsupported.map(featureText).join('、') }}
        </el-tag>
      </div>
    </el-dialog>

    <el-dialog v-model="historyVisible" title="同步记录" width="min(760px, 94vw)">
      <el-table v-records="780" :cell-style="recordCell" :cell-class-name="recordField"
                :data="historyRows" border>
        <el-table-column label="平台" width="120">
          <template #default="{ row }">{{ platformText(row.platform) }}</template>
        </el-table-column>
        <el-table-column label="结果" width="120">
          <template #default="{ row }">{{ pushStatusText(row.status) }}</template>
        </el-table-column>
        <el-table-column label="发布版本" width="175">
          <template #default="{ row }">{{ formatDateTime(row.source_published_at) || '—' }}</template>
        </el-table-column>
        <el-table-column prop="operator" label="操作人" width="120" />
        <el-table-column label="时间">
          <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="原因" min-width="140">
          <template #default="{ row }">{{ pushErrorText(row) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="100">
          <template #default="{ row }">
            <el-button v-if="canRetry(row)" link :disabled="busy || syncing" @click="retry(row)">重试</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-dialog>
  </div>
</template>

<script setup>
import { vRecords, recordCell, recordField } from './components/recordLayout'
import PageHead from '@/shared/PageHead.vue'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { admin } from '@/shared/api'
import { formatDateTime } from '@/shared/format'
import RichEditor from './editor/RichEditor.vue'
import MediaPicker from './editor/MediaPicker.vue'
import CoverCropper from './editor/CoverCropper.vue'
import CoverImage from '@/shared/CoverImage.vue'
import ContentPreviewBlocks from './editor/ContentPreviewBlocks.vue'
import {
  featureText, invalidDocMessage, platformText, pushErrorText, pushStatusText,
  searchabilityNote, searchStateType, SEARCH_STATE_TEXT, warningsMessage
} from './editor/contentText.js'
import { downloadBlob } from './registryImport.js'

const route = useRoute()
const postId = Number(route.params.id)
const rich = ref(null)
const picker = ref(null)
const sidebar = ref(null)
const editorWidth = window.matchMedia?.('(max-width: 960px)')
const compact = ref(editorWidth?.matches || false)
function onEditorWidth(event) { compact.value = event.matches }
const title = ref('')
const doc = ref({ type: 'doc', content: [] })
const styleKey = ref('builtin:classic')
const styles = ref([])
const mediaUrls = ref({})
const confirmed = ref(false)
const llms = ref([])
const llm = ref('')
const prompts = ref([])
const promptTemplate = ref(null)
const prompt = ref('')
const imagePrompt = ref('')
const busy = ref(false)
const saving = ref(false)
const jobMessage = ref('')
const jobError = ref(false)
const generatedText = ref('')
const generatedImages = ref([])
const previewVisible = ref(false)
const previewPages = ref([])
const previewTarget = ref('html')
const previewIndex = ref(0)
const previewLoading = ref(false)
const previewWarning = ref('')
const previewError = ref('')
let previewRequest = 0
const ready = ref(false)
const loadError = ref('')
const status = ref('DRAFT')
const hasRevision = ref(false)
const updatedAt = ref('')
const publishedAt = ref('')
const publishing = ref(false)
const searchability = ref(null)
const syncing = ref(false)
const syncJob = ref(false)
const syncVersion = ref('')
const saveFailed = ref(false)
const savedSignature = ref('')
const publication = ref({ author: '', location: '', cover_media_id: '', tags: [] })
const categories = ref([])
const coverUrl = computed(() => mediaUrls.value[publication.value.cover_media_id] || '')
const tagsText = computed({
  get: () => (publication.value.tags || []).join('，'),
  set: (value) => {
    const tags = String(value || '')
      .split(/[,，、\n]/)
      .map(tag => tag.trim().slice(0, 20))
      .filter(Boolean)
    publication.value.tags = [...new Set(tags)].slice(0, 10)
  },
})
const pickerTarget = ref('body')
const cropper = ref(null)
const signature = computed(() => JSON.stringify([title.value, doc.value, styleKey.value, publication.value]))
function countText(node) {
  if (node.type === 'text') return Array.from(node.text.replace(/\s/gu, '')).length
  return (node.content || []).reduce((count, child) => count + countText(child), 0)
}
const bodyCount = computed(() => countText(doc.value))
const dirty = computed(() => ready.value && signature.value !== savedSignature.value)
const statusLabel = computed(() => ({ DRAFT: '草稿', PUBLISHED: hasRevision.value ? '已发布 · 有修订稿' : '已发布', OFFLINE: '已下线' })[status.value])
const publishLabel = computed(() => ({ DRAFT: '发布到 OCAP', PUBLISHED: '发布更新', OFFLINE: '重新发布' })[status.value])
const canPublish = computed(() => status.value !== 'PUBLISHED' || hasRevision.value || dirty.value)
const saveState = computed(() => {
  if (!ready.value) return '加载中'
  if (saving.value) return '正在保存'
  if (saveFailed.value) return '保存失败'
  if (dirty.value) return '有未保存改动'
  return '已保存'
})
const draftVisible = ref(false)
const platforms = ref([])
const selectedAccounts = ref([])
const pushResults = ref([])
const historyVisible = ref(false)
const historyRows = ref([])
let pollTimer = null
let pollVersion = 0

function applyPost(post) {
  status.value = post.status || status.value
  hasRevision.value = Boolean(post.has_revision)
  updatedAt.value = post.updated_at || updatedAt.value
  publishedAt.value = post.published_at || publishedAt.value
  confirmed.value = Boolean(post.text_confirmed)
  searchability.value = post.searchability || searchability.value
}

async function refreshSearchability() {
  try {
    const post = await admin.contentPost(postId)
    searchability.value = post.searchability || null
  } catch (err) {
    ElMessage.error(err?.message || '可检索性检查刷新失败')
  }
}

async function load() {
  try {
    const post = await admin.contentPost(postId)
    title.value = post.title === '未命名内容' ? '' : post.title
    doc.value = post.doc || { type: 'doc', content: [] }
    styleKey.value = post.style_key
    categories.value = post.categories || []
    publication.value = { author: '', location: '', cover_media_id: '', tags: [], ...post.publication }
    mediaUrls.value = post.media_urls || {}
    applyPost(post)
    savedSignature.value = signature.value
    ready.value = true
  } catch (err) {
    loadError.value = err.message || '内容加载失败'
    return
  }
  const [styleResult, models, templates] = await Promise.allSettled([
    admin.styleTemplates(), admin.llmOptions(), admin.promptTemplates()
  ])
  if (styleResult.status === 'fulfilled') styles.value = styleResult.value
  if (models.status === 'fulfilled') {
    llms.value = models.value
    llm.value = llms.value[0]?.service_type || ''
  }
  if (templates.status === 'fulfilled') prompts.value = templates.value
}
function reportError(err, fallback) {
  if (err?.code === 'CONTENT_INVALID_DOC') ElMessage.error(invalidDocMessage(err.details, doc.value))
  else ElMessage.error(err?.message || fallback)
}
// 返回是否保存成功；失败时 publish()/confirmText() 必须中止（GR-C-002-F02）
async function saveDraft({ silent = false } = {}) {
  if (saving.value || !ready.value) return false
  saving.value = true
  saveFailed.value = false
  try {
    const data = await admin.updateContentPost(postId, {
      title: title.value, doc: doc.value, style_key: styleKey.value, publication: publication.value, updated_at: updatedAt.value || undefined
    })
    const note = warningsMessage(data?.warnings, data?.warning_total, doc.value)
    if (note) {
      // 服务端已丢弃/归一化部分格式：让编辑器显示将被保存的结果
      if (data.doc) doc.value = data.doc
      ElMessage.warning(note)
    }
    if (data) applyPost(data)
    savedSignature.value = signature.value
    if (!silent && !note) ElMessage.success(status.value === 'PUBLISHED' ? '修订稿已保存' : '草稿已保存')
    return true
  } catch (err) {
    saveFailed.value = true
    reportError(err, '保存失败')
    return false
  } finally {
    saving.value = false
  }
}
async function publish() {
  if (publishing.value || !canPublish.value) return
  publishing.value = true
  try {
    if (!(await saveDraft({ silent: true }))) return
    await admin.previewContent({ title: title.value, doc: doc.value, style_key: styleKey.value, check_publish: true })
    try {
      await ElMessageBox.confirm(
        `「${title.value}」将在 Web 门户和微信小程序向所有已登录用户展示。确认${publishLabel.value}？`,
        publishLabel.value, { type: 'warning', confirmButtonText: publishLabel.value, cancelButtonText: '返回编辑' }
      )
    } catch { return }
    const post = await admin.publishContentPost(postId, updatedAt.value || undefined)
    if (post) applyPost(post)
    if (post?.searchability?.state === 'PENDING') {
      ElMessage.info('图片文字待识别，可刷新查看进度')
    } else if (searchabilityNote(post?.searchability)) {
      ElMessage.warning(searchabilityNote(post?.searchability))
    }
    ElMessage.success('已发布到 OCAP')
  } catch (err) {
    if (err?.code === 'POST_INCOMPLETE') {
      ElMessage.error(err.details?.missing?.includes('title') ? '请填写文章标题' : '请填写正文或插入素材')
    } else {
      reportError(err, '发布失败')
    }
  } finally {
    publishing.value = false
  }
}
async function confirmText() {
  if (!(await saveDraft({ silent: true }))) return
  try {
    const post = await admin.confirmContentText(postId, updatedAt.value || undefined)
    if (post) applyPost(post)
    confirmed.value = true
    ElMessage.success('文案已确认')
  } catch (err) {
    ElMessage.error(err?.message || '确认失败')
  }
}
function preview() {
  previewVisible.value = true
  return loadPreview(previewTarget.value)
}
async function loadPreview(target) {
  const request = ++previewRequest
  previewTarget.value = target
  previewIndex.value = 0
  previewPages.value = []
  previewLoading.value = true
  previewError.value = ''
  previewWarning.value = ''
  try {
    const data = await admin.previewContent({ doc: doc.value, style_key: styleKey.value, format: target })
    if (request !== previewRequest) return
    previewPages.value = data.pages || []
    previewWarning.value = warningsMessage(data.warnings, data.warning_total, doc.value)
  } catch (err) {
    if (request !== previewRequest) return
    previewError.value = err?.code === 'CONTENT_INVALID_DOC'
      ? invalidDocMessage(err.details, doc.value) : err?.message || '预览失败'
  } finally {
    if (request === previewRequest) previewLoading.value = false
  }
}
function onPasteDropped({ images }) {
  ElMessage.warning(`已忽略 ${images} 张外链图片，请通过素材库或上传插入图片`)
}
function openPicker(kind) {
  pickerTarget.value = kind === 'cover' ? 'cover' : 'body'
  if (compact.value) sidebar.value?.close()
  picker.value?.open(kind === 'video' ? 'VIDEO' : 'IMAGE')
}
function onMedia(item) {
  if (pickerTarget.value === 'cover') {
    if (item.kind !== 'image') { ElMessage.warning('封面请选择图片'); return }
    cropper.value?.open(item)
    return
  }
  rich.value?.insertMedia(item.kind, item.mediaId, item.url)
}
function insertMedia(kind, id, url) {
  rich.value?.insertMedia(kind, id, url)
}
function applyCover(item) {
  publication.value = { ...publication.value, cover_media_id: item.mediaId, cover_crop: item.crop }
  mediaUrls.value[item.mediaId] = item.url
}
function recropCover() {
  if (compact.value) sidebar.value?.close()
  cropper.value?.open({ kind: 'image', mediaId: publication.value.cover_media_id, url: coverUrl.value }, publication.value.cover_crop)
}
function removeCover() {
  const { cover_crop, ...rest } = publication.value
  publication.value = { ...rest, cover_media_id: '' }
}
async function saveCandidate(id) {
  await admin.saveMedia(id)
  ElMessage.success('已存入素材库')
}
function applyTemplate(id) {
  const row = prompts.value.find((item) => item.id === id)
  if (row) prompt.value = row.prompt
}
async function savePrompt() {
  if (!prompt.value.trim()) {
    ElMessage.error('请输入提示词')
    return
  }
  try {
    const { value } = await ElMessageBox.prompt('模板名称', '保存为模板')
    const row = await admin.createPromptTemplate({ name: value, prompt: prompt.value })
    prompts.value = await admin.promptTemplates()
    promptTemplate.value = row.id
    ElMessage.success('已保存模板')
  } catch (err) {
    if (err !== 'cancel') ElMessage.error(err.message || '保存失败')
  }
}
function textToDoc(text) {
  const blocks = String(text).split(/\n\n+/).filter(Boolean).map((part) => ({
    type: 'paragraph',
    content: [{ type: 'text', text: part }]
  }))
  return { type: 'doc', content: blocks }
}
async function insertText() {
  if (JSON.stringify(doc.value?.content || []) !== '[]') {
    try {
      await ElMessageBox.confirm('将覆盖当前正文，是否继续？', '提示', { type: 'warning', confirmButtonText: '确认覆盖', confirmButtonClass: 'button-confirm-danger' })
    } catch { return }
  }
  doc.value = textToDoc(generatedText.value)
}
function poll(jobId, onSuccess, { sync = false } = {}) {
  const version = ++pollVersion
  busy.value = true
  syncJob.value = sync
  jobError.value = false
  jobMessage.value = sync ? '正在同步…' : '生成中…'
  const started = Date.now()
  async function refresh() {
    if (Date.now() - started > 10 * 60 * 1000) {
      stopPoll()
      jobError.value = true
      jobMessage.value = sync ? '同步仍在处理，请在同步记录中查看结果' : '生成超时，请刷新任务列表查看'
      return
    }
    try {
      const job = await admin.contentJob(jobId)
      if (version !== pollVersion) return
      if (job.status === 'SUCCEEDED') {
        await onSuccess(job.result || {})
        if (version !== pollVersion) return
        stopPoll()
        jobMessage.value = sync ? '同步处理结束，请查看各平台结果' : '生成成功'
      } else if (job.status === 'FAILED') {
        stopPoll()
        jobError.value = true
        jobMessage.value = `${sync ? '同步' : '生成'}失败：${job.error_message || job.error_code}`
        if (sync) ElMessage.error(jobMessage.value)
      } else {
        pollTimer = setTimeout(refresh, 2000)
      }
    } catch {
      if (version !== pollVersion) return
      stopPoll()
      jobError.value = true
      jobMessage.value = '无法查询任务状态，请稍后查看记录'
      if (sync) ElMessage.warning(jobMessage.value)
    }
  }
  pollTimer = setTimeout(refresh, 2000)
}
function stopPoll() {
  pollVersion += 1
  busy.value = false
  if (pollTimer) clearTimeout(pollTimer)
  pollTimer = null
}
async function generateText() {
  if (!prompt.value.trim()) {
    ElMessage.error('请输入提示词')
    return
  }
  try {
    const job = await admin.aiText({ prompt: prompt.value, service_type: llm.value || undefined })
    poll(job.id, (result) => { generatedText.value = result.text || '' })
  } catch (err) {
    jobError.value = true
    jobMessage.value = err.message || '生成失败'
    if (err.code === 'LLM_NOT_CONFIGURED') jobMessage.value = '请先配置大语言模型'
  }
}
async function generateImage() {
  if (!imagePrompt.value.trim()) {
    ElMessage.error('请输入配图描述')
    return
  }
  try {
    const job = await admin.aiImage({ prompt: imagePrompt.value })
    poll(job.id, (result) => { generatedImages.value = result.media || [] })
  } catch (err) {
    jobError.value = true
    jobMessage.value = err.message || '生成失败'
  }
}
async function generateVideo() {
  try {
    const job = await admin.aiVideo({ post_id: postId })
    poll(job.id, (result) => {
      generatedImages.value = result.media || []
      ElMessage.success('视频已生成并存入素材库')
    })
  } catch (err) {
    jobError.value = true
    jobMessage.value = err.message || '生成失败'
    if (err.code === 'TEXT_NOT_CONFIRMED') jobMessage.value = '请先确认文案'
  }
}
async function openDrafts() {
  if (status.value !== 'PUBLISHED') return
  try {
    platforms.value = await admin.platformAccounts()
  } catch (err) {
    ElMessage.error(err.message || '无法加载平台账户')
    return
  }
  syncVersion.value = publishedAt.value
  syncJob.value = false
  pushResults.value = []
  selectedAccounts.value = []
  draftVisible.value = true
}
async function pushDrafts() {
  if (!selectedAccounts.value.length) {
    ElMessage.warning('请至少选择一个平台')
    return
  }
  if (syncing.value || busy.value) return
  syncing.value = true
  try {
    const data = await admin.pushDrafts(postId, selectedAccounts.value, syncVersion.value || undefined)
    pushResults.value = data.pushes || []
    if (data.job_id) {
      poll(data.job_id, async () => {
        const history = await admin.draftHistory(postId, { batch_id: data.batch_id })
        pushResults.value = history.results || pushResults.value
      }, { sync: true })
    }
  } catch (err) {
    ElMessage.error(err.message || '同步失败')
  } finally {
    syncing.value = false
  }
}
function canRetry(row) {
  return status.value === 'PUBLISHED' && row.mode === 'AUTO' &&
    ['FAILED', 'UNKNOWN'].includes(row.status) && row.error_code !== 'POST_VERSION_CHANGED' &&
    (!row.source_published_at || row.source_published_at === publishedAt.value)
}
async function retry(row) {
  if (syncing.value || busy.value) return
  syncing.value = true
  try {
    const data = await admin.retryDraft(row.id)
    poll(data.job_id, async () => {
      const history = await admin.draftHistory(postId)
      if (history.results) {
        historyRows.value = history.results
        if (draftVisible.value) pushResults.value = [data.push, ...pushResults.value].map(
          (item) => history.results.find((result) => result.id === item.id) || item
        )
      }
    }, { sync: true })
  } catch (err) {
    ElMessage.error(err.message || '重试失败')
  } finally {
    syncing.value = false
  }
}
async function openHistory() {
  try {
    const data = await admin.draftHistory(postId)
    historyRows.value = data.results || []
    historyVisible.value = true
  } catch (err) {
    ElMessage.error(err.message || '无法加载同步记录')
  }
}
async function exportPack(row) {
  try {
    const blob = await admin.exportPack(postId, row.platform, row.source_published_at || syncVersion.value || undefined)
    downloadBlob(blob, `content_${postId}_${row.platform}.zip`)
  } catch (err) {
    ElMessage.error(err.message || '导出失败')
  }
}
async function copyPack(row) {
  try {
    const data = await admin.copyPack(postId, row.platform, row.source_published_at || syncVersion.value || undefined)
    await navigator.clipboard.writeText(data.text)
    ElMessage.success('已复制')
  } catch (err) {
    ElMessage.warning(err.message || '复制失败，请从内容包获取')
  }
}
onMounted(() => {
  editorWidth?.addEventListener('change', onEditorWidth)
  load()
})
onBeforeUnmount(() => {
  editorWidth?.removeEventListener('change', onEditorWidth)
  stopPoll()
})
</script>

<style scoped src="./editor/preview-colors.css"></style>

<style scoped>
.page.content-editor-page { padding: 12px; }
.editor-status, .preview-controls {
  display: flex; flex-wrap: wrap; align-items: center; gap: 10px;
  margin-bottom: 14px; color: var(--muted);
}
.editor-sync { margin-inline-start: auto; }
.editor-layout {
  display: grid; grid-template-columns: minmax(0, 7fr) minmax(300px, 3fr);
  align-items: start; gap: 14px; width: 100%;
}
.editor-sidebar { display: grid; gap: 12px; min-width: 0; }
.editor-sidebar-trigger { justify-self: start; }
.editor-sidebar-header { display: flex; align-items: center; justify-content: space-between; }
dialog.editor-sidebar:not([open]) { display: none; }
dialog.editor-sidebar {
  position: fixed; inset: 0 0 0 auto; box-sizing: border-box; margin: 0; padding: 16px;
  width: min(360px, 92vw); max-height: none; height: 100%; align-content: start;
  border-width: 1px; border-style: solid; border-color: var(--line); background: var(--bg); color: var(--text);
}
dialog.editor-sidebar::backdrop { background: var(--el-overlay-color-lighter); }
.editor-canvas, .side-panel {
  min-width: 0; border-width: 1px; border-style: solid; border-color: var(--line);
  border-radius: var(--radius-md); background: var(--surface);
}
.editor-canvas { overflow: clip; container: editor-canvas / inline-size }
.editor-status { padding: 12px 16px; border-radius: var(--admin-control); background: var(--admin-tint); }
.editor-footer { padding-bottom: max(10px, env(safe-area-inset-bottom)) }
@container editor-canvas (max-width: 560px) {
  .editor-footer .editor-footer-actions { display: grid; grid-template-columns: 1fr auto 1fr; width: 100% }
  .editor-footer .editor-footer-actions :deep(.el-button) { min-width: 0; padding-inline: 6px; min-height: 44px }
  .editor-title { padding: 16px 12px 0 }
}
.editor-title { display: flex; width: 100%; padding: 24px 20px 0; margin-inline: auto; box-sizing: border-box; }
.editor-title :deep(.el-input__wrapper) {
  min-width: 0; padding-inline: 0; font-size: clamp(18px, 2vw, 27px); font-weight: 650;
  --editor-title-shadow: none;
  box-shadow: var(--editor-title-shadow);
}
.editor-title :deep(.el-input__wrapper.is-focus) { outline: 1px solid var(--accent); outline-offset: 4px; }
.editor-footer {
  position: sticky; bottom: 0; z-index: 2;
  display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px;
  padding: 10px 14px; border-top: 1px solid var(--line); background: var(--surface);
}
.editor-footer-actions { display: flex; flex-wrap: wrap; gap: 6px; margin-inline-start: auto; }
.editor-footer-actions :deep(.el-button) { margin: 0; }
.side-panel { padding: 12px 14px; }
.side-panel summary { font-weight: 650; cursor: pointer; }
.side-content { display: grid; gap: 9px; margin-top: 12px; }
.control-label { color: var(--muted); font-size: 13px; }
.generated { padding-top: 10px; border-top: 1px solid var(--line); }
.generated-text { max-height: 60vh; min-height: 240px; overflow: auto; white-space: pre-wrap; font-size: 13px; margin-bottom: 8px; }
.generated-images { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
.generated-image img, .generated-image video { width: 100%; height: 90px; object-fit: cover; }
.platform-options { display: grid; margin-block: 12px; }
.content-preview-article {
  margin: 14px auto 0; padding: 18px; border-width: 1px; border-style: solid; border-color: var(--line);
  border-radius: var(--radius-md); background: var(--content-preview-paper); color: var(--content-preview-ink);
  overflow-wrap: anywhere;
}
.content-preview-article h2 { margin: 0 0 16px; }
.preview-mobile { width: min(375px, 100%); box-sizing: border-box; }
.preview-controls { margin-top: 12px; }
.content-preview-article :deep(img), .content-preview-article :deep(video) { max-width: 100%; }
@media (max-width: 960px) {
  .editor-layout { grid-template-columns: minmax(0, 1fr); }
}
</style>
