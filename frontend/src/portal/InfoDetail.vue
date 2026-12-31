<template>
  <div class="page info-detail-page">
    <header v-if="postId" class="page-head">
      <h2 id="info-detail-title">{{ title || '信息公开' }}</h2>
      <router-link v-if="loaded" :to="{ path:'/cyber', state:{ articleTitle:title } }" class="ask-about-post">问赛博 ↗</router-link>
    </header>
    <PageHead v-else-if="!phone" id="info-detail-title" :title="title || '信息公开'">
      <router-link v-if="loaded" :to="{ path:'/cyber', state:{ articleTitle:title } }" class="ask-about-post">问赛博 ↗</router-link>
      <router-link to="/info" class="info-reading-back">← 返回列表</router-link>
    </PageHead>
    <article class="info-reading-sheet" aria-labelledby="info-detail-title">
      <div v-if="failed" class="card info-missing">
        <p>内容不存在或已下线</p>
        <router-link v-if="phone" to="/info" class="info-reading-back">返回列表</router-link>
      </div>
      <p v-else-if="!loaded" role="status">正在加载文章…</p>
      <template v-else>
        <header v-if="phone" class="article-heading">
          <div class="article-tools">
            <div class="article-tags">
              <span v-if="publication.category">{{ publication.category }}</span>
              <span v-for="tag in publication.tags" :key="tag">{{ tag }}</span>
            </div>
            <router-link :to="{ path:'/cyber', state:{ articleTitle:title } }" class="ask-about-post">问赛博 ↗</router-link>
          </div>
          <h1 id="info-detail-title">{{ title }}</h1>
          <div class="info-publication info-detail-meta">
            <span v-if="publication.author">署名：{{ publication.author }}</span>
            <time v-if="publishedAt" :datetime="publishedAt">{{ formatDateTime(publishedAt) }}</time>
            <span v-if="publication.location && !['未知','未填写'].includes(publication.location)">{{ publication.location }}</span>
          </div>
        </header>
        <div v-else class="info-publication info-detail-meta">
          <span>署名：{{ publication.author || '未署名' }}</span>
          <span>发布地点：{{ publication.location || '未填写' }}</span>
          <time :datetime="publishedAt">发布时间：{{ formatDateTime(publishedAt) }}</time>
        </div>
        <div v-if="!phone && publication.tags?.length" class="info-tags info-detail-tags">
          <span v-for="tag in publication.tags" :key="tag" class="info-tag">{{ tag }}</span>
        </div>
        <p class="muted">如为转载或整理内容，请以原发布方的原文为准。</p>
        <div class="info-reading-body" v-html="pageHtml" />
      </template>
    </article>
    <PagerBar v-if="pageCount > 1" panel unit="页" role="navigation" aria-label="文章分页"
              :total="pageCount" :page="page" :page-size="1" :sizable="false" @change="turnPage" />
    <InfoDiscussion :mobile="phone" v-if="loaded && articleId" :key="articleId"
                    class="info-reading-sheet" :post-id="articleId" :interaction-enabled="interactionEnabled" />
  </div>
</template>

<script setup>
import { useIsWide } from '@/layout/useBreakpoint'
import PageHead from '@/shared/PageHead.vue'
import PagerBar from '@/shared/PagerBar.vue'
import InfoDiscussion from './parts/InfoDiscussion.vue'
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { infoApi } from '@/shared/api'
import { formatDateTime } from '@/shared/format'

const props = defineProps({ postId: [Number, String] })
const desktop = useIsWide()
const phone = computed(() => !props.postId && !desktop.value)
function turnPage(value) {
  page.value = value
  if (phone.value && window.scrollY) window.scrollTo(0,0)
}
const route = useRoute()
const articleId = props.postId ?? route.params.id
const title = ref('')
const publishedAt = ref('')
const publication = ref({})
const pages = ref([])
const page = ref(1)
const failed = ref(false)
const loaded = ref(false)
const interactionEnabled = ref(true)
const pageCount = computed(() => pages.value.length)
const pageHtml = computed(() => pages.value[page.value - 1]?.html || '')

onMounted(async () => {
  try {
    const data = await infoApi.detail(articleId, 'html')
    title.value = data.title
    publishedAt.value = data.published_at
    publication.value = data.publication || {}
    pages.value = data.pages || []
    interactionEnabled.value = data.interaction_enabled !== false
    loaded.value = true
  } catch (e) {
    failed.value = true // 404 或任意错误：显示"内容不存在或已下线"，不留空白（REQ-FUNC-160）
  }
})
</script>

<style scoped>
.article-tools { display:flex; align-items:center; justify-content:space-between; color:var(--accent-text); font-size:13px }
.article-tags { display:flex; flex-wrap:wrap; gap:6px; min-width:0 }
.article-tags span { padding:4px 9px; font-size:12px; background:var(--tint); border-radius:var(--radius-sm) }
.article-tools .ask-about-post { flex:none; margin-left:8px }
.article-heading h1 { font-size:21px; line-height:1.5; margin:8px 0; color:var(--reader-heading) }
html .portal-shell .article-heading .info-detail-meta { justify-content:flex-start; font-size:13px; margin-bottom:16px; padding-bottom:14px; gap:4px 12px }
@media (max-width:767.98px) {
  html .portal-shell .info-detail-page .info-reading-sheet { padding:16px; border-radius:var(--panel-radius) }
  .info-reading-body { overflow-x:auto }
  .info-detail-page:has(.mobile-discussion) { padding-bottom:calc(68px + env(safe-area-inset-bottom)) }
}
</style>
