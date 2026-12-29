<template>
  <router-link v-for="item in items" :key="item.id" :to="'/info/' + item.id"
               class="news" :class="[item.placement, { seen:item.is_read, card:item.placement }]">
    <strong v-if="item.placement === 'pin'" class="badge">置顶</strong>
    <div class="copy">
      <h2 class="info-record-title">
        <span v-if="item.placement === 'feature'" class="badge" :class="{ floating:cover(item) && !broken.has(cover(item)) }">精选</span>
        <span v-for="(part,i) in parts(item.title)" :key="i" :class="{ hit:i % 2 }">{{ part }}</span>
      </h2>
      <p v-if="!item.placement && item.summary">
        <span v-for="(part,i) in parts(item.summary)" :key="i" :class="{ hit:i % 2 }">{{ part }}</span>
      </p>
      <div class="byline">
        <span class="source">
          <template v-if="item.placement === 'feature' && item.publication?.author">{{ item.publication.author }} · </template>
          <time v-if="item.published_at">{{ displayDate(item.published_at) }}</time>
        </span>
        <template v-if="item.placement === 'pin'">
          <span v-if="item.publication?.pin_until">置顶至 {{ item.publication.pin_until }}</span>
        </template>
        <template v-else-if="interactive">
          <span v-if="item.read_count != null">阅读 {{ item.read_count }}</span>
          <span v-if="item.like_count != null">赞 {{ item.like_count }}</span>
          <span v-if="item.comment_count != null">留言 {{ item.comment_count }}</span>
        </template>
      </div>
      <div v-if="item.placement !== 'pin' && item.publication?.tags?.length" class="info-tags">
        <span v-for="tag in item.publication.tags" :key="tag" class="info-tag">{{ tag }}</span>
      </div>
    </div>
    <span v-if="item.placement === 'pin'" aria-hidden="true">›</span>
    <CoverImage v-if="item.placement !== 'pin' && cover(item) && !broken.has(cover(item))"
                class="picture" :src="cover(item)" loading="lazy"
                :crop="cover(item) === item.publication.cover_url ? item.publication.cover_crop : undefined"
                @error.capture="broken.add(cover(item))" />
  </router-link>
</template>

<script setup>
import { reactive } from 'vue'
import CoverImage from '@/shared/CoverImage.vue'
const props = defineProps({ items:Array, query:String, interactive:Boolean })
const broken = reactive(new Set())
const year = String(new Date().getFullYear())
function displayDate(value) {
  return value.startsWith(year) ? value.slice(5,10).replace('-', ' 月 ') + ' 日' : value.slice(0,10)
}
function cover({ publication:p, placement }) {
  return placement === 'feature' ? p?.cover_url || p?.cover_thumbnail_url : p?.cover_thumbnail_url || p?.cover_url
}
function parts(text) {
  if (!props.query) return [text]
  const escaped = props.query.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  return text.split(new RegExp('(' + escaped + ')', 'i'))
}
</script>

<style scoped>
.news { display:flex; align-items:center; gap:12px; padding:14px 0; color:var(--text); text-decoration:none; overflow:hidden }
.news + .news:not(.card) { border-top:1px solid var(--line) }
.news.card { margin:0 0 12px; padding:12px }
.copy { flex:1; min-width:0; overflow-wrap:anywhere }
.news h2 { font-size:16px; margin:0; color:inherit }
.seen h2 { color:var(--muted) }
.news p { font-size:13px; margin:5px 0; color:var(--muted); line-height:1.55; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden }
.byline { display:flex; flex-wrap:wrap; gap:3px 9px; font-size:12px; color:var(--muted); margin-top:7px }
.picture { width:min(22vw,98px); aspect-ratio:1.22; border-radius:var(--radius-md) }
.picture:has(:deep(.has-crop)) { aspect-ratio:2.35 }
.news.feature { position:relative; flex-direction:column-reverse; align-items:stretch; padding:0; gap:0 }
.feature .picture { width:100%; aspect-ratio:2.35; border-radius:0 }
.feature .copy { padding:14px }
.badge { display:inline-block; padding:2px 6px; border-radius:var(--radius-btn); font-size:12px; background:var(--tint); color:var(--accent-text); vertical-align:2px }
.feature .badge { margin-right:7px }
.hit { color:var(--accent-text); background:var(--tint) }
.news .info-tags { margin-top:8px }
.news .info-tag { font-size:12px; border-color:var(--line); max-width:100%; white-space:normal; overflow-wrap:anywhere }
.news:not(.feature) h2 { font-size:15px }
.pin .badge { flex:none; color:var(--expense-color) }
.news .floating { position:absolute; z-index:1; top:10px; left:10px; background:var(--surface) }
.feature .picture:not(:has(.has-crop)) { height:min(44vw,240px) }
.news:not(.pin) .source { margin-right:auto }
</style>
