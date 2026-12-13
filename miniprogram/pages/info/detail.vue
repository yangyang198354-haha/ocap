<template>
  <ThemeRoot>
    <view class="page">
      <view class="page-head">
        <view class="page-title">{{ title || '信息公开' }}</view>
        <text class="link" @click="navigatePortal('/pages/info/index')">← 返回列表</text>
      </view>
      <view v-if="failed" class="card">内容不存在或已下线</view>
      <view v-else-if="!loaded" class="card muted">加载中…</view>
      <template v-else>
        <view class="card">
          <view class="muted">作者：{{ publication.author || '未署名' }}</view>
          <view class="muted">发布地点：{{ publication.location || '未填写' }}</view>
          <view class="muted">发布时间：{{ formatDateTime(publishedAt) }}</view>
          <rich-blocks :blocks="pages[index]?.blocks || []" :theme="theme" :api-base="apiBase" />
        </view>
        <PagerBar v-if="pages.length > 1" :total="pages.length" :page="index + 1" :page-size="1" :sizable="false" @page="index = $event - 1" />
        <InfoDiscussion v-if="id" :post-id="id" />
      </template>
    </view>
  </ThemeRoot>
</template>

<script setup>
import ThemeRoot from '@/components/ThemeRoot.vue'
import InfoDiscussion from '@/components/InfoDiscussion.vue'
import PagerBar from '@/components/PagerBar.vue'
import { ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import { api } from '@/utils/api'
import RichBlocks from '@/components/RichBlocks.vue'
import { formatDateTime } from '@/utils/labels'
import { navigatePortal } from '@/utils/menu'

const title = ref('')
const publishedAt = ref('')
const pages = ref([])
const theme = ref({})
const index = ref(0)
const id = ref('')
const publication = ref({})
const loaded = ref(false)
const failed = ref(false)
const apiBase = import.meta.env.VITE_API_BASE || '/api/v1'

onLoad(async (options) => {
  id.value = options?.id || ''
  try {
    if (!id.value) throw new Error('缺少文章编号')
    const data = await api.infoPost(id.value)
    title.value = data.title
    publishedAt.value = data.published_at
    pages.value = data.pages || []
    theme.value = data.theme || {}
    publication.value = data.publication || {}
    loaded.value = true
  } catch (e) {
    failed.value = true
  }
})
</script>
