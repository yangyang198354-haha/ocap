<template>
  <div class="page info-detail-page">
    <article class="info-reading-sheet" aria-labelledby="info-detail-title">
      <router-link to="/info" class="info-reading-back">← 返回列表</router-link>
      <PageHead id="info-detail-title" :title="title || '信息公开'" />
      <div v-if="failed" class="card info-missing">
        <p>内容不存在或已下线</p>
      </div>
      <template v-else>
        <div class="info-publication info-detail-meta">
          <span>作者：{{ publication.author || '未署名' }}</span>
          <span>发布地点：{{ publication.location || '未填写' }}</span>
          <time :datetime="publishedAt">发布时间：{{ formatDateTime(publishedAt) }}</time>
        </div>
        <div class="info-reading-body" v-html="pageHtml" />
        <nav v-if="pageCount > 1" class="row info-reading-pagination" aria-label="文章分页">
          <el-button :disabled="pageIndex === 0" @click="pageIndex -= 1">上一页</el-button>
          <span class="muted">{{ pageIndex + 1 }} / {{ pageCount }}</span>
          <el-button :disabled="pageIndex >= pageCount - 1" @click="pageIndex += 1">下一页</el-button>
        </nav>
        <InfoDiscussion v-if="loaded && route.params.id" :key="route.params.id" :post-id="route.params.id" />
        <footer class="info-reading-footer">
          <router-link to="/info" class="info-reading-back">← 返回列表</router-link>
        </footer>
      </template>
    </article>
  </div>
</template>

<script setup>
import PageHead from '@/shared/PageHead.vue'
import InfoDiscussion from './parts/InfoDiscussion.vue'
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { infoApi } from '@/shared/api'
import { formatDateTime } from '@/shared/format'

const route = useRoute()
const title = ref('')
const publishedAt = ref('')
const publication = ref({})
const pages = ref([])
const pageIndex = ref(0)
const failed = ref(false)
const loaded = ref(false)
const pageCount = computed(() => pages.value.length)
const pageHtml = computed(() => pages.value[pageIndex.value]?.html || '')

onMounted(async () => {
  try {
    const data = await infoApi.detail(route.params.id, 'html')
    title.value = data.title
    publishedAt.value = data.published_at
    publication.value = data.publication || {}
    pages.value = data.pages || []
    loaded.value = true
  } catch (e) {
    failed.value = true // 404 或任意错误：显示"内容不存在或已下线"，不留空白（REQ-FUNC-160）
  }
})
</script>
