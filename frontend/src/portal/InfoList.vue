<template>
  <div class="page">
    <PageHead title="信息公开" description="公告、公示与小区动态" />
    <div class="card">
      <el-empty v-if="!items.length" description="暂无公开信息" />
      <article v-for="item in items" :key="item.id" class="list-item info-record">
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
    </div>
    <PagerBar panel :total="count" :page="page" :page-size="pageSize"
              @change="goto" @update:page-size="setPageSize" />
  </div>
</template>

<script setup>
import PageHead from '@/shared/PageHead.vue'
import CoverImage from '@/shared/CoverImage.vue'
import PagerBar from '@/shared/PagerBar.vue'
import { onMounted } from 'vue'
import { infoApi } from '@/shared/api'
import { formatDateTime } from '@/shared/format'
import { usePaging } from '@/shared/usePaging'

const { items, total: count, page, pageSize, reload, goto, setPageSize } = usePaging({
  fetch: (params) => infoApi.list(params)
})
onMounted(reload)
</script>
