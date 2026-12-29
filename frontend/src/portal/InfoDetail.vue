<template>
  <div class="page info-detail-page">
    <header v-if="postId" class="page-head">
      <h2 id="info-detail-title">{{ title || '信息公开' }}</h2>
      <router-link v-if="loaded" :to="{ path:'/cyber', state:{ articleTitle:title } }" class="ask-about-post">问赛博 ↗</router-link>
    </header>
    <PageHead v-else id="info-detail-title" :title="title || '信息公开'">
      <router-link v-if="loaded" :to="{ path:'/cyber', state:{ articleTitle:title } }" class="ask-about-post">问赛博 ↗</router-link>
      <router-link to="/info" class="info-reading-back">← 返回列表</router-link>
    </PageHead>
    <article class="info-reading-sheet" aria-labelledby="info-detail-title">
      <div v-if="failed" class="card info-missing">
        <p>内容不存在或已下线</p>
      </div>
      <template v-else>
        <div class="info-publication info-detail-meta">
          <span>作者：{{ publication.author || '未署名' }}</span>
          <span>发布地点：{{ publication.location || '未填写' }}</span>
          <time :datetime="publishedAt">发布时间：{{ formatDateTime(publishedAt) }}</time>
        </div>
        <div v-if="publication.tags?.length" class="info-tags info-detail-tags">
          <span v-for="tag in publication.tags" :key="tag" class="info-tag">{{ tag }}</span>
        </div>
        <div class="info-reading-body" v-html="pageHtml" />
      </template>
    </article>
    <PagerBar v-if="pageCount > 1" panel unit="页" role="navigation" aria-label="文章分页"
              :total="pageCount" :page="page" :page-size="1" :sizable="false" @change="page = $event" />
    <InfoDiscussion v-if="loaded && articleId" :key="articleId"
                    class="info-reading-sheet" :post-id="articleId" :interaction-enabled="interactionEnabled" />
  </div>
</template>

<script setup>
import PageHead from '@/shared/PageHead.vue'
import PagerBar from '@/shared/PagerBar.vue'
import InfoDiscussion from './parts/InfoDiscussion.vue'
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { infoApi } from '@/shared/api'
import { formatDateTime } from '@/shared/format'

const props = defineProps({ postId: [Number, String] })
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
