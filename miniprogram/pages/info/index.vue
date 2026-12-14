<template>
  <ThemeRoot>
    <view class="page">
      <view class="page-head">
        <view class="page-title">信息公开</view>
      </view>
      <view v-if="loading && !items.length" class="card muted">正在加载信息</view>
      <view v-else-if="error" class="card muted">{{ error }} <text class="link" @click="load(page)">重试</text></view>
      <view v-else-if="!items.length" class="card muted">暂无公开信息</view>
      <view v-for="item in items" :key="item.id" class="card info-record" @click="open(item)">
        <image v-if="item.publication?.cover_thumbnail_url || item.publication?.cover_url" class="cover"
          :src="mediaUrl(item.publication.cover_thumbnail_url || item.publication.cover_url)" mode="aspectFill" lazy-load />
        <view class="title">{{ item.title }}</view>
        <view class="muted">作者：{{ item.publication?.author || '未署名' }}</view>
        <view class="muted">发布地点：{{ item.publication?.location || '未填写' }}</view>
        <view class="muted">发布时间：{{ formatDateTime(item.published_at) }}</view>
        <view v-if="item.summary" class="info-summary">{{ item.summary }}</view>
      </view>
      <PagerBar :total="total" :page="page" :page-size="pageSize" @page="load" @size="resize" />
    </view>
  </ThemeRoot>
</template>

<script setup>
import ThemeRoot from '@/components/ThemeRoot.vue'
import PagerBar from '@/components/PagerBar.vue'
import { onShow } from '@dcloudio/uni-app'
import { api } from '@/utils/api'
import { mediaUrl } from '@/utils/http'
import { formatDateTime } from '@/utils/labels'
import { useNumberedPaging } from '@/utils/paging'

const { items, total, page, pageSize, loading, error, load, resize } = useNumberedPaging(api.infoPosts)
function open(item) {
  uni.navigateTo({ url: `/pages/info/detail?id=${item.id}` })
}
onShow(() => load(page.value))
</script>

<style scoped>
.cover { width: 100%; height: 168px; display: block; border-radius: var(--radius-md); margin-bottom: 12px; }
.info-record .muted { margin-top: 4px; }
.info-summary { margin-top: 8px; overflow-wrap: anywhere; }
</style>
