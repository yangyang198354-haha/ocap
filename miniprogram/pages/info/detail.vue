<template>
  <ThemeRoot hide-tabs>
    <view class="article-reader" :class="{ 'with-interaction': interactionEnabled }">
      <view v-if="failed" class="card">内容不存在或已下线</view>
      <view v-else-if="!loaded" class="card muted">加载中…</view>
      <template v-else>
        <view class="card reading-card">
          <view v-if="publication.category || publication.tags?.length" class="article-tags">
            <text v-if="publication.category" class="article-tag">{{ publication.category }}</text>
            <text v-for="tag in publication.tags" :key="tag" class="article-tag">{{ tag }}</text>
          </view>
          <view class="article-heading">{{ title }}</view>
          <view class="article-meta">
            <text v-if="publication.author">署名：{{ publication.author }}</text>
            <text v-if="publishedAt">{{ formatDateTime(publishedAt) }}</text>
            <text v-if="publication.location && publication.location !== '未知'">{{ publication.location }}</text>
          </view>
          <view class="muted">如为转载或整理内容，请以原发布方的原文为准。</view>
          <rich-blocks :blocks="pages[index]?.blocks || []" :theme="theme" :api-base="apiBase" />
        </view>
        <PagerBar v-if="pages.length > 1" :total="pages.length" :page="index + 1" :page-size="1" :sizable="false" @page="index = $event - 1" />
        <view id="article-comments"><InfoDiscussion v-if="id" :post-id="id" :interaction-enabled="interactionEnabled"
          @interaction-closed="interactionEnabled = false" /></view>
      </template>
    </view>
  </ThemeRoot>
</template>

<script setup>
import ThemeRoot from '@/components/ThemeRoot.vue'
import InfoDiscussion from '@/components/InfoDiscussion.vue'
import PagerBar from '@/components/PagerBar.vue'
import { ref } from 'vue'
import { onShareAppMessage, onShareTimeline, onLoad } from '@dcloudio/uni-app'
import { usePageShare } from '@/utils/usePageShare'
import { validShareId } from '@/utils/share'
import { article } from '@/utils/contentCache'
import { getToken } from '@/utils/http'
import RichBlocks from '@/components/RichBlocks.vue'
import { formatDateTime } from '@/utils/labels'

const title = ref('')
const publishedAt = ref('')
const pages = ref([])
const theme = ref({})
const index = ref(0)
const id = ref('')
const publication = ref({})
const loaded = ref(false)
const interactionEnabled = ref(false)
const failed = ref(false)
const sharePage = usePageShare('info', () => loaded.value ? { id: id.value } : null)
onShareAppMessage(sharePage.message)
onShareTimeline(sharePage.timeline)


const apiBase = import.meta.env.VITE_API_BASE || '/api/v1'

onLoad(async (options) => {
  id.value = options?.id || ''
  try {
    if (!validShareId(id.value)) throw new Error('缺少文章编号')
    const token = getToken()
    const data = await article(id.value)
    if (token !== getToken()) return
    title.value = data.title
    publishedAt.value = data.published_at
    pages.value = data.pages || []
    theme.value = data.theme || {}
    publication.value = data.publication || {}
    interactionEnabled.value = data.interaction_enabled !== false
    loaded.value = true
  } catch (e) {
    failed.value = true
  }
})
</script>

<style scoped>
.article-reader { padding-bottom:env(safe-area-inset-bottom); overflow-wrap:anywhere }
.article-reader.with-interaction { padding-bottom:calc(78px + env(safe-area-inset-bottom)) }
.reading-card { padding:18px 16px }
.article-tags { display:flex; flex-wrap:wrap; gap:6px; margin-bottom:8px }
.article-tag { display:inline-block; background:var(--welcome-tint); padding:4px 9px; color:var(--accent-text); font-size:12px; border-radius:var(--radius-sm) }
.article-heading { font-size:21px; font-weight:700; line-height:1.5 }
.article-meta { color:var(--muted); font-size:12px; display:flex; flex-wrap:wrap; gap:6px 12px; margin:10px 0 16px; border-bottom:1px solid var(--line); padding-bottom:14px }
</style>
