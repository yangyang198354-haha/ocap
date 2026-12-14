<template>
  <ThemeRoot>
    <view class="page">
      <view class="page-head">
        <view class="page-title">信息公开</view>
      </view>
      <view v-if="!feed.loading && !feed.error && !feed.items.length" class="card muted">暂无公开信息</view>
      <view v-for="item in feed.items" :key="item.id" class="card info-record" @click="open(item)">
        <image v-if="item.publication?.cover_thumbnail_url || item.publication?.cover_url" class="cover"
          :src="mediaUrl(item.publication.cover_thumbnail_url || item.publication.cover_url)" mode="aspectFill" lazy-load />
        <view class="title">{{ item.title }}</view>
        <view class="muted">作者：{{ item.publication?.author || '未署名' }}</view>
        <view class="muted">发布地点：{{ item.publication?.location || '未填写' }}</view>
        <view class="muted">发布时间：{{ formatDateTime(item.published_at) }}</view>
        <view v-if="item.summary" class="info-summary">{{ item.summary }}</view>
      </view>
      <view class="info-list-footer muted">
        <text v-if="feed.loading" role="status">正在加载信息</text>
        <view v-else-if="feed.error">
          <text role="status">{{ feed.error }}</text>
          <button class="info-load-more" @click="loadMore">重试</button>
        </view>
        <button v-else-if="feed.hasMore" class="info-load-more" @click="loadMore">加载更多</button>
        <text v-else-if="feed.items.length" role="status">已显示全部</text>
      </view>
    </view>
  </ThemeRoot>
</template>

<script setup>
import ThemeRoot from '@/components/ThemeRoot.vue'
import { onLoad, onPullDownRefresh, onReachBottom } from '@dcloudio/uni-app'
import { reactive } from 'vue'
import { api } from '@/utils/api'
import { mediaUrl } from '@/utils/http'
import { formatDateTime } from '@/utils/labels'
import { createInfoFeed, newInfoFeedState } from '../../../shared/info-feed.mjs'

const feed = reactive(newInfoFeedState())
const { loadMore, reset } = createInfoFeed(feed, api.infoPosts)
function open(item) {
  uni.navigateTo({ url: `/pages/info/detail?id=${item.id}` })
}
onLoad(loadMore)
onReachBottom(() => { if (!feed.error) loadMore() })
onPullDownRefresh(async () => {
  await reset()
  uni.stopPullDownRefresh()
})
</script>

<style scoped>
.cover { width: 100%; height: 168px; display: block; border-radius: var(--radius-md); margin-bottom: 12px; }
.info-record .muted { margin-top: 4px; }
.info-summary { margin-top: 8px; overflow-wrap: anywhere; }
.info-list-footer { text-align: center; padding: 12px; }
.info-load-more { margin: 4px auto; font-size: 13px; color: var(--accent-text); background: transparent; }
.info-load-more::after { border: 0; }
</style>
