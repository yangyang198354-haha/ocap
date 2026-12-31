<template>
  <div class="page" :class="{ split: wide }">
    <PageHead v-if="desktop" title="信息公开" description="公告、公示与小区动态">
      <template v-if="wide">
        <input v-model.trim="search" type="search" aria-label="搜索已加载的公告" placeholder="搜索已加载的标题、摘要或署名" />
        <button v-for="name in modes" :key="name" class="filter" :aria-pressed="mode === name" @click="mode = name">{{ name }}</button>
        <button class="filter" @click="reverse = !reverse">{{ reverse ? '最早优先 ↑' : '最新优先 ↓' }}</button>
        <router-link to="/resolutions">议事记录 ↗</router-link>
      </template>
      <el-button :disabled="feed.loading" @click="reset">刷新</el-button>
    </PageHead>
    <component :is="desktop ? 'div' : InfoDiscovery"
               v-bind="desktop ? {} : { feed, filters, total, tag, interactive }"
               @apply="applyFilters" @clear="tag = '全部'; applyFilters({})">
      <nav class="category-bar" aria-label="文章标签">
        <div ref="categoryStrip" class="category-strip" :class="{ expanded:desktop && expanded }">
          <button v-for="name in labels" :key="name" class="category-tab"
                  :aria-pressed="name === tag" @click="selectCategory(name)">{{ name }}</button>
        </div>
        <button v-if="labels.length > 1" class="category-expand" :aria-expanded="expanded"
                :aria-label="expanded ? '收起标签' : '展开标签'" @click="toggleCategories" />
      </nav>
      <InfoSheet v-if="!desktop && expanded" title="选择标签" @dismiss="toggleCategories">
        <div class="tag-options">
          <button v-for="name in labels" :key="name" class="filter" :aria-pressed="name === tag" @click="selectCategory(name)">{{ name }}</button>
        </div>
      </InfoSheet>
    </component>
    <div class="reader-layout">
      <div ref="readerList" :class="{ card:desktop }" class="reader-list">
        <template v-if="desktop">
          <p v-if="feed.items.length && !rows.length" class="muted">已加载的公告中没有匹配项</p>
          <el-empty v-if="!feed.items.length && !feed.loading && !feed.error" description="暂无公开信息" />
          <article v-for="item in rows" :key="item.id" class="list-item info-record"
                   :class="{ selected: wide && current === item, unread: wide && !marks.read.includes(item.id) }"
                   @click.capture="choose($event,item)">
            <router-link v-if="item.publication?.cover_url" :to="`/info/${item.id}`" class="info-cover-link" tabindex="-1" aria-hidden="true">
              <CoverImage class="info-cover" :src="item.publication.cover_thumbnail_url || item.publication.cover_url"
                          :crop="item.publication.cover_thumbnail_url ? undefined : item.publication.cover_crop" loading="lazy" />
            </router-link>
            <div class="info-record-body">
              <h2 class="info-record-title"><router-link :to="`/info/${item.id}`">{{ item.title }}</router-link></h2>
              <div class="info-publication">
                <span>署名：{{ item.publication?.author || '未署名' }}</span>
                <span>发布地点：{{ item.publication?.location || '未填写' }}</span>
                <time :datetime="item.published_at">发布时间：{{ formatDateTime(item.published_at) }}</time>
              </div>
              <div v-if="item.publication?.tags?.length" class="info-tags">
                <span v-for="name in item.publication.tags" :key="name" class="info-tag">{{ name }}</span>
              </div>
              <p v-if="item.summary" class="info-summary">{{ item.summary }}</p>
            </div>
          </article>
        </template>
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
      <section v-if="wide && current" :key="current.id" class="reader-pane">
        <div class="reader-actions">
          <button class="filter" :aria-pressed="marks.saved.includes(current.id)" title="保存在当前浏览器" @click="toggle('saved')">
            {{ marks.saved.includes(current.id) ? '★ 已收藏' : '☆ 收藏' }}
          </button>
          <button class="filter" @click="toggle('read')">{{ marks.read.includes(current.id) ? '标为未读' : '标为已读' }}</button>
          <router-link :to="'/info/' + current.id">单独打开 ↗</router-link>
        </div>
        <InfoDetail :post-id="current.id" />
      </section>
    </div>
  </div>
</template>

<script setup>
import InfoSheet from './parts/InfoSheet.vue'
import InfoDiscovery from './parts/InfoDiscovery.vue'
import { discoveryParams } from './parts/infoDiscovery'
import InfoDetail from './InfoDetail.vue'
import { useIsWide } from '@/layout/useBreakpoint'
import PageHead from '@/shared/PageHead.vue'
import CoverImage from '@/shared/CoverImage.vue'
import { computed, inject, nextTick, onActivated, onBeforeUnmount, onDeactivated, onMounted, reactive, ref, watch } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'
import { infoApi } from '@/shared/api'
import { formatDateTime } from '@/shared/format'
import { createInfoFeed, newInfoFeedState } from '../../../shared/info-feed.mjs'

defineOptions({ name: 'InfoList' })

const feed = reactive(newInfoFeedState())
const labels = ref(['全部'])
const tag = ref('全部')
const expanded = ref(false)
const categoryStrip = ref(null)
const readerList = ref(null)
const desktop = useIsWide()
const filters = ref({})
const interactive = ref(true)
const total = ref(0)
function applyFilters(value) {
  filters.value = value
  expanded.value = false
  if (window.scrollY) window.scrollTo(0, 0)
  reset()
}
const { loadMore, reset } = createInfoFeed(feed, async params => {
  const criteria = desktop.value ? {} : filters.value
  try {
    return await infoApi.list({ ...params, ...discoveryParams(criteria, tag.value) })
  } catch (error) {
    if (error.code !== 'INFO_INTERACTION_DISABLED' || !criteria.sort || filters.value !== criteria) throw error
    interactive.value = false
    applyFilters({ ...criteria, sort:'' })
  }
}, (data, page) => {
  if (page !== 1) return
  interactive.value = data.interaction_enabled !== false
  if (!interactive.value && filters.value.sort) filters.value = { ...filters.value, sort:'' }
  total.value = data.count ?? data.results.length
  labels.value = ['全部', ...(data.tags || [])]
  // 公众号标签可能被调整，刷新时回到有效的标签。
  if (!labels.value.includes(tag.value)) nextTick(() => selectCategory('全部'))
})

// 列表由 KeepAlive 缓存，阅读后就地更新，避免重置游标和滚动位置。
const engagement = inject('infoEngagement', ref(null))
watch(engagement, update => {
  if (desktop.value || !update) return
  const index = feed.items.findIndex(item => String(item.id) === String(update.id))
  if (index < 0) return
  if (update.stats.interaction_enabled === false) interactive.value = false
  if (filters.value.read === 'unread') {
    feed.items.splice(index, 1)
    total.value = Math.max(0, total.value - 1)
    return
  }
  const item = feed.items[index]
  item.is_read = true
  for (const key of ['read_count','like_count','comment_count']) {
    if (update.stats[key] != null) item[key] = update.stats[key]
  }
})

function revealCategory() {
  nextTick(() => categoryStrip.value?.querySelector('[aria-pressed="true"]')
    ?.scrollIntoView?.({ block: 'nearest', inline: 'nearest' }))
}
function toggleCategories() {
  expanded.value = !expanded.value
  if (!expanded.value) revealCategory()
}
function selectCategory(name) {
  expanded.value = false
  revealCategory()
  if (name === tag.value) return
  tag.value = name
  selected.value = null
  if (readerList.value) readerList.value.scrollTop = 0
  reset()
}
const wide = useIsWide('(min-width: 1100px)')
const user = inject('portalProfileId', ref(null))
const modes = ['全部状态', '我的收藏', '仅未读']
const mode = ref(modes[0])
const search = ref('')
const reverse = ref(false)
const selected = ref(null)
const marks = reactive({ saved: [], read: [] })
const storageKey = computed(() => user.value && 'ocap_info:' + user.value)
watch(storageKey, key => {
  let data
  try { data = key && JSON.parse(localStorage.getItem(key)) } catch { /* 仅在本次页面保存 */ }
  for (const kind of ['saved','read']) marks[kind] = Array.isArray(data?.[kind]) ? data[kind] : []
}, { immediate: true })
const rows = computed(() => {
  if (!wide.value) return feed.items
  const keyword = search.value.toLowerCase()
  const items = feed.items.filter(item => {
    if (mode.value === '我的收藏' && !marks.saved.includes(item.id)) return false
    if (mode.value === '仅未读' && marks.read.includes(item.id)) return false
    return [item.title,item.summary,item.publication?.author,(item.publication?.tags || []).join(' ')].join(' ').toLowerCase().includes(keyword)
  })
  return reverse.value ? items.reverse() : items
})
const current = computed(() => rows.value.find(item => item.id === selected.value) || rows.value[0])
function toggle(kind) {
  const id = current.value.id
  marks[kind] = marks[kind].includes(id) ? marks[kind].filter(value => value !== id) : [...marks[kind], id]
  try { if (storageKey.value) localStorage.setItem(storageKey.value, JSON.stringify(marks)) } catch { /* 存储受限 */ }
}
function choose(event,item) {
  if (!wide.value || event.button || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return
  event.preventDefault()
  selected.value = item.id
  if (mode.value === '仅未读') mode.value = modes[0]
  if (!marks.read.includes(item.id)) toggle('read')
}
const endOfList = ref(null)
let observer
let active = false
let detailScroll = null

watch(desktop, () => {
  if (active) reset()
  else detailScroll = null
})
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
.category-bar { display:flex; align-items:flex-start; gap:8px; min-width:0; margin-bottom:14px; border-bottom:1px solid var(--line) }
.category-strip { display:flex; flex:1; min-width:0; gap:0 20px; overflow-x:auto; scrollbar-width:thin }
.category-strip.expanded { flex-wrap:wrap }
.category-tab,.category-expand { flex:none; cursor:pointer; color:var(--muted); font:inherit; border:0; background:none; min-height:44px; padding:0 2px }
.category-tab { white-space:nowrap; border-bottom:3px solid transparent }
.category-tab:hover,.category-tab[aria-pressed=true] { color:var(--accent-text,var(--accent)) }
.category-tab[aria-pressed=true] { border-color:var(--accent); font-weight:650 }
.category-expand { width:44px; display:grid; place-items:center }
.category-expand::before { content:""; width:8px; height:8px; border:solid currentColor; border-width:0 2px 2px 0; transform:translateY(-2px) rotate(45deg) }
.category-expand[aria-expanded=true]::before { transform:translateY(2px) rotate(225deg) }
.info-list-footer { text-align: center; }
.info-list-footer p { margin: 0; padding: 12px; }
.split :deep(.page-actions) { display:flex; gap:8px; align-items:center; flex-wrap:wrap }
.split .reader-layout { display:grid; grid-template-columns:minmax(290px,34%) minmax(0,1fr); height:calc(100dvh - 274px); min-height:490px; gap:14px }
.split .reader-list,.reader-pane { min-width:0; overflow:auto; scrollbar-width:thin; margin:0; padding:12px; background:var(--panel-bg); border:1px solid var(--panel-edge); border-radius:var(--panel-radius) }
.split .info-record { position:relative; padding:16px; border-radius:var(--radius-md); cursor:pointer }
.split .info-record:hover,.split .selected { background:var(--tint) }
.split .unread::after { content:''; position:absolute; top:12px; right:6px; width:6px; height:6px; border-radius:50%; background:var(--accent) }
.split .info-summary,.split .info-publication span:nth-child(2) { display:none }
.split .info-cover-link { width:68px; flex:none }
.split .info-cover { width:100%; height:auto }
.split .info-record-title a { color:var(--text) }
.split .info-record-title { font-size:15px }
.reader-pane :deep(.info-detail-page) { padding:0; margin:0; max-width:none }
.reader-actions { display:flex; gap:10px; align-items:center; justify-content:flex-end; padding:6px }
.filter,.split input { font:inherit; border:1px solid var(--line); background:var(--surface); color:var(--text); padding:8px 12px; border-radius:var(--radius-btn) }
.filter { cursor:pointer }
.filter:hover,.filter[aria-pressed=true] { color:var(--accent-text); background:var(--tint) }
@media(prefers-reduced-motion:no-preference) {
  .reader-pane { animation:open-reader .2s ease-out }
  @keyframes open-reader { from { opacity:.4; transform:translateX(12px) } }
}
@media (max-width:767.98px) {
  .category-bar { margin:4px 0 10px }
  .category-strip { scrollbar-width:none; mask-image:linear-gradient(to right,black calc(100% - 18px),transparent) }
  .category-tab { font-size:14px }
  .category-expand { border-left:1px solid var(--line) }
  .tag-options { display:flex; flex-wrap:wrap; gap:8px }
  .tag-options button { min-height:44px; overflow-wrap:anywhere }
}
</style>
