<template>
  <div class="page">
    <PageHead title="信息公开" description="公告、公示与小区动态">
      <el-button :disabled="feed.loading" @click="reset">刷新</el-button>
    </PageHead>
    <div class="card">
      <el-empty v-if="!feed.items.length && !feed.loading && !feed.error" description="暂无公开信息" />
      <article v-for="item in feed.items" :key="item.id" class="list-item info-record">
        <router-link v-if="item.publication?.cover_url" :to="`/info/${item.id}`" class="info-cover-link" tabindex="-1" aria-hidden="true">
          <CoverImage class="info-cover" :src="item.publication.cover_thumbnail_url || item.publication.cover_url"
                      :crop="item.publication.cover_thumbnail_url ? undefined : item.publication.cover_crop" loading="lazy" />
        </router-link>
        <div class="info-record-body">
          <h2 class="info-record-title"><router-link :to="`/info/${item.id}`">{{ item.title }}</router-link></h2>
          <div class="info-publication">
            <span>作者：{{ item.publication?.author || '未署名' }}</span>
            <span>发布地点：{{ item.publication?.location || '未填写' }}</span>
            <time :datetime="item.published_at">发布时间：{{ formatDateTime(item.published_at) }}</time>
          </div>
          <p v-if="item.summary" class="info-summary">{{ item.summary }}</p>
        </div>
      </article>
      <div ref="endOfList" class="info-list-footer">
        <p v-if="feed.loading" class="muted" role="status">正在加载信息</p>
        <template v-else-if="feed.error">
          <p class="muted" role="status">{{ feed.error }}</p>
          <el-button text @click="loadMore">重试</el-button>
        </template>
        <el-button v-else-if="feed.hasMore" text @click="loadMore">加载更多</el-button>
        <p v-else-if="feed.items.length" class="muted" role="status">已显示全部</p>
      </div>
    </div>
  </div>
</template>

<script setup>
import PageHead from '@/shared/PageHead.vue'
import CoverImage from '@/shared/CoverImage.vue'
import { nextTick, onActivated, onBeforeUnmount, onDeactivated, onMounted, reactive, ref, watch } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'
import { infoApi } from '@/shared/api'
import { formatDateTime } from '@/shared/format'
import { createInfoFeed, newInfoFeedState } from '../../../shared/info-feed.mjs'

defineOptions({ name: 'InfoList' })

const feed = reactive(newInfoFeedState())
const { loadMore, reset } = createInfoFeed(feed, infoApi.list)
const endOfList = ref(null)
let observer
let active = false
let detailScroll = null

function observeEnd() {
  observer?.disconnect()
  if (active && endOfList.value && !feed.loading && !feed.error && feed.hasMore) {
    observer?.observe(endOfList.value)
  }
}

async function activate() {
  if (active) return
  active = true
  if (typeof IntersectionObserver !== 'undefined') {
    observer = new IntersectionObserver((entries) => {
      if (active && !feed.error && entries.some((entry) => entry.isIntersecting)) loadMore()
    }, { rootMargin: '0px 0px 160px 0px' })
  }
  const scroll = detailScroll ?? 0
  if (detailScroll === null) reset()
  detailScroll = null
  await nextTick()
  if (!active) return
  if (window.scrollY !== scroll) window.scrollTo(0, scroll)
  observeEnd()
}

function deactivate() {
  active = false
  observer?.disconnect()
  observer = undefined
}

onBeforeRouteLeave((to) => {
  detailScroll = /^\/info\/[^/]+\/?$/.test(to.path) ? window.scrollY : null
})
watch(() => [feed.loading, feed.error, feed.hasMore], observeEnd, { flush: 'post' })
onMounted(activate)
onActivated(activate)
onDeactivated(deactivate)
onBeforeUnmount(deactivate)
</script>

<style scoped>
.info-list-footer { text-align: center; }
.info-list-footer p { margin: 0; padding: 12px; }
</style>
