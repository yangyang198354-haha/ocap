<template>
  <ThemeRoot :motion="motion">
    <view class="disclosure">
      <view class="discovery-top">
        <view class="search-box">
          <view class="magnify" aria-hidden="true" />
          <input class="search-input" v-model="input" maxlength="80" confirm-type="search" placeholder="搜索公告、文章、历史资料"
            @confirm="search" />
          <text v-if="input || query" class="clear" role="button" aria-label="清空搜索" @click="clearSearch">×</text>
          <text class="search-action" role="button" @click="search">搜索</text>
        </view>
        <view class="category-line">
          <scroll-view class="categories" scroll-x :show-scrollbar="false" :scroll-into-view="'topic-' + selectedIndex">
            <text v-for="(name,i) in labels" :id="'topic-' + i" :key="name" class="category" role="button"
              :class="{ chosen: selectedIndex === i }" @click="choose(name)">{{ name }}</text>
          </scroll-view>
          <view class="all-cats" role="button" aria-label="展开分类" @click="panel = 'categories'">⌄</view>
        </view>
      </view>

      <view v-for="item in curated" :key="item.id" class="card spotlight" :class="{ seen: item.is_read }" @click="open(item)">
        <view v-if="item.placement === 'pin'" class="pin-row">
          <view class="pin-label">置顶</view>
          <view class="pin-body">
            <view class="title">{{ item.title }}</view>
            <view class="byline">{{ item.date }} · 置顶至 {{ item.publication.pin_until }}</view>
          </view>
          <text class="muted">›</text>
        </view>
        <view v-else>
          <view v-if="item.cover && item.publication.image_version" class="feature-image">
            <CachedImage priority :src="item.cover" :version="item.publication.image_version" @error="item.cover = ''" />
          </view>
          <image v-else-if="item.cover" class="feature-image" :src="item.cover" mode="aspectFill" @error="item.cover = ''" />
          <view class="feature-copy">
            <view class="title"><text class="feature-label" :class="{ floating: item.cover }">精选</text>{{ item.title }}</view>
            <view class="byline">
              <text class="source">{{ item.author }}{{ item.author ? ' · ' : '' }}{{ item.date }}</text>
              <text v-if="interactionEnabled && item.read_count != null">阅读 {{ item.read_count }}</text>
              <text v-if="interactionEnabled && item.like_count != null">赞 {{ item.like_count }}</text>
              <text v-if="interactionEnabled && item.comment_count != null">留言 {{ item.comment_count }}</text>
            </view>
            <view v-if="item.publication?.tags?.length" class="tag-row">
              <text v-for="tag in item.publication.tags" :key="tag" class="tag-chip">{{ tag }}</text>
            </view>
          </view>
        </view>
      </view>

      <view class="feed-heading">
        <text>{{ query ? '搜索结果' : category || (filtered ? '筛选结果' : '最新发布') }}{{ showCount ? ' · ' + total + ' 篇' : '' }}</text>
        <view class="filter-button" role="button" @click="openFilters">筛选{{ applied.length ? ' (' + applied.length + ')' : '' }} ☷</view>
      </view>
      <view v-if="applied.length || query" class="facets">
        <text v-if="query" class="facet" @click="clearSearch">{{ query }} ×</text>
        <text v-for="part in applied" :key="part.key" class="facet" @click="remove(part.key)">{{ part.label }} ×</text>
      </view>
      <view v-if="!feed.loading && !feed.error && !feed.items.length" class="card info-empty">
        <view>{{ showCount ? '未找到相关文章' : '暂无公开信息' }}</view>
        <button v-if="showCount" class="btn btn--compact" @click="clearAll">查看全部文章</button>
      </view>
      <view v-if="ordinary.length" class="card articles">
        <view v-for="item in ordinary" :key="item.id" class="info-record" :class="{ seen: item.is_read }" @click="open(item)">
          <view class="item-body">
            <view class="title"><text v-for="(part,i) in item.heading" :key="i" :class="{ hit: part.hit }">{{ part.value }}</text></view>
            <view v-if="item.summary" class="info-summary"><text v-for="(part,i) in item.excerpt" :key="i" :class="{ hit: part.hit }">{{ part.value }}</text></view>
            <view class="byline">
              <text class="source">{{ item.date }}</text>
              <text v-if="interactionEnabled && item.read_count != null">阅读 {{ item.read_count }}</text>
              <text v-if="interactionEnabled && item.like_count != null">赞 {{ item.like_count }}</text>
              <text v-if="interactionEnabled && item.comment_count != null">留言 {{ item.comment_count }}</text>
            </view>
            <view v-if="item.publication?.tags?.length" class="tag-row">
              <text v-for="tag in item.publication.tags" :key="tag" class="tag-chip">{{ tag }}</text>
            </view>
          </view>
          <view v-if="item.cover && item.publication.image_version" class="thumb">
            <CachedImage :src="item.cover" :version="item.publication.image_version" @error="item.cover = ''" />
          </view>
          <image v-else-if="item.cover" class="thumb" :src="item.cover" mode="aspectFill" lazy-load @error="item.cover = ''" />
        </view>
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
      <view v-if="panel" class="sheet-shade">
        <view class="sheet-backdrop" @click="panel = ''" @touchmove.stop.prevent />
        <view class="discovery-sheet" role="dialog">
          <view class="feed-heading">{{ panel === 'categories' ? '选择分类' : '筛选' }}<text class="clear" @click="panel = ''">关闭</text></view>
          <scroll-view scroll-y class="sheet-body">
            <view v-if="panel === 'categories'" class="options">
              <text v-for="name in labels" :key="name" class="pill-option" :class="{ chosen: name === (category || '全部') }" @click="choose(name)">{{ name }}</text>
            </view>
            <block v-else>
              <view v-for="group in groups" :key="group.key">
                <view class="group-title">{{ group.title }}</view>
                <view class="options">
                  <text v-for="option in group.options" :key="option.label" class="pill-option"
                    :class="{ chosen: draft[group.key] === option.value }" @click="selectFilter(group.key, option.value)">{{ option.label }}</text>
                </view>
                <view v-if="group.key === 'period' && draft.period === 'custom'" class="date-range">
                  <picker mode="date" :value="draft.start || today" :end="draft.end || today" @change="draft.start = $event.detail.value">
                    <view class="pill-option">{{ draft.start || '开始日期' }}</view>
                  </picker>
                  <text>至</text>
                  <picker mode="date" :value="draft.end || today" :start="draft.start" :end="today" @change="draft.end = $event.detail.value">
                    <view class="pill-option">{{ draft.end || '结束日期' }}</view>
                  </picker>
                </view>
              </view>
            </block>
          </scroll-view>
          <view v-if="panel === 'filter'" class="filter-actions">
            <button class="btn btn--secondary" @click="draft = defaults()">重置</button>
            <button class="btn" :disabled="invalidDates" @click="apply">确定{{ previewCount == null ? '' : '（' + previewCount + ' 篇）' }}</button>
          </view>
        </view>
      </view>
    </view>
  </ThemeRoot>
</template>

<script setup>
import { navigatePortal } from '@/utils/menu'
import ThemeRoot from '@/components/ThemeRoot.vue'
import { usePortalMotion } from '@/utils/portalMotion'
import { onLoad, onPullDownRefresh, onReachBottom, onShow } from '@dcloudio/uni-app'
import { computed, reactive, ref, onUnmounted, watch } from 'vue'
import { api } from '@/utils/api'
import CachedImage from '@/components/CachedImage.vue'
import { newsWindow } from '@/utils/contentCache'
import { getToken, mediaUrl } from '@/utils/http'
import { createInfoFeed, newInfoFeedState } from '../../../shared/info-feed.mjs'

const defaults = () => ({ period: '', start: '', end: '', sort: '', read: '' })
const feed = reactive(newInfoFeedState())
const total = ref(0)
const input = ref('')
const query = ref('')
const category = ref('')
const labels = ref(['全部'])
const selectedIndex = computed(() => Math.max(0, labels.value.indexOf(category.value)))
const filter = ref(defaults())
const draft = ref(defaults())
const interactionEnabled = ref(true)
const panel = ref('')
const localDate = () => new Date(Date.now() + 8 * 3600000).toISOString().slice(0, 10)
const today = ref(localDate())
const year = computed(() => Number(today.value.slice(0, 4)))
const groups = computed(() => [
  { key: 'period', title: '发布时间', options: [
    { label: '不限', value: '' }, { label: '近 7 天', value: '7' }, { label: '近 30 天', value: '30' },
    { label: '今年', value: String(year.value) },
    ...[1, 2].map(n => ({ label: year.value - n + ' 年', value: String(year.value - n) })),
    { label: '自定义', value: 'custom' }
  ] },
  { key: 'sort', title: '排序方式', options: [
    { label: '最新发布', value: '' },
    ...(interactionEnabled.value ? [
      { label: '阅读最多', value: 'read_count' }, { label: '评论最多', value: 'comment_count' }
    ] : [])
  ] },
  { key: 'read', title: '阅读状态', options: [
    { label: '全部', value: '' }, { label: '未读', value: 'unread' }, { label: '已读', value: 'read' }
  ] }
])
const invalidDates = computed(() => draft.value.period === 'custom' &&
  (!draft.value.start || !draft.value.end || draft.value.start > draft.value.end || draft.value.end > today.value))
const applied = computed(() => groups.value.filter(g => filter.value[g.key]).map(g => ({
  key: g.key, label: filter.value[g.key] === 'custom' ? filter.value.start + ' 至 ' + filter.value.end :
    g.options.find(o => o.value === filter.value[g.key])?.label
})))
const filtered = computed(() => !!applied.value.length)
const showCount = computed(() => !!(category.value || query.value || filtered.value) && !feed.error && !feed.loading)
const curated = computed(() => feed.items.filter(i => i.placement))
const ordinary = computed(() => feed.items.filter(i => !i.placement))

function dates({ period, start, end }) {
  if (!period) return {}
  if (period === 'custom') return { start, end }
  if (period.length === 4) return { start: period + '-01-01', end: period + '-12-31' }
  return { start: new Date(Date.parse(today.value + 'T00:00:00Z') - (Number(period) - 1) * 86400000).toISOString().slice(0, 10), end: today.value }
}
function highlight(value, keyword) {
  if (!value || !keyword) return [{ value, hit: false }]
  const parts = []
  const lower = value.toLowerCase()
  const needle = keyword.toLowerCase()
  let from = 0
  for (let i = lower.indexOf(needle); i >= 0; i = lower.indexOf(needle, from)) {
    parts.push({ value: value.slice(from, i) }, { value: value.slice(i, i + keyword.length), hit: true })
    from = i + keyword.length
  }
  parts.push({ value: value.slice(from) })
  return parts
}
function criteria(f) {
  return { discovery: 1, q: query.value, tag: category.value, sort: f.sort, read: f.read, ...dates(f) }
}
const previewCount = ref(null)
watch([panel, draft], (_, previous, cancel) => {
  previewCount.value = null
  if (panel.value !== 'filter' || invalidDates.value) return
  const params = criteria(draft.value)
  if (!feed.loading && !feed.error && JSON.stringify(params) === JSON.stringify(criteria(filter.value))) {
    previewCount.value = total.value
    return
  }
  let current = true
  const timer = setTimeout(async () => {
    try {
      const data = await api.infoPosts({ ...params, count_only: 1 })
      if (current) previewCount.value = data.count
    } catch { /* 预估数量失败仍允许提交筛选 */ }
  }, 300)
  cancel(() => { current = false; clearTimeout(timer) })
}, { deep: true })
let forceRefresh = false, supportsSync = false
function defaultFeed() { return !query.value && !category.value && !Object.values(filter.value).some(Boolean) }
async function fetchPage(params) {
  const q = query.value
  let data
  try {
    const request = { ...params, ...criteria(filter.value) }
    if (params.page === 1 && defaultFeed()) {
      data = await newsWindow('feed', request, forceRefresh)
      supportsSync = Array.isArray(data.order)
    } else data = await api.infoPosts({ ...request, sync: 1 })
  }
  catch (error) {
    if (error.code !== 'INFO_INTERACTION_DISABLED' || !filter.value.sort) throw error
    setInteraction(false)
    return reset()
  }
  return { ...data, results: data.results.map(item => {
    const pub = item.publication || {}
    const cover = item.placement === 'feature' ? pub.cover_url || pub.cover_thumbnail_url : pub.cover_thumbnail_url || pub.cover_url
    const date = item.published_at?.slice(0, 10) || ''
    return { ...item, author: pub.author, cover: cover ? mediaUrl(cover) : '',
      date: date.startsWith(String(year.value)) ? date.slice(5).replace('-', ' 月 ') + ' 日' : date,
      heading: highlight(item.title, q), excerpt: highlight(item.summary, q) }
  }) }
}
const { loadMore, reset, refreshHead } = createInfoFeed(feed, fetchPage, (data, page) => {
  setInteraction(data.interaction_enabled)
  if (page === 1) {
    labels.value = ['全部', ...(data.tags || [])]
    total.value = data.count ?? data.results.length
  }
})
function setInteraction(enabled) {
  if (typeof enabled !== 'boolean') return
  interactionEnabled.value = enabled
  if (enabled) return
  draft.value.sort = ''
  filter.value.sort = ''
}
function reload() {
  panel.value = ''
  uni.pageScrollTo?.({ scrollTop: 0, duration: 0 })
  return reset()
}
function search() {
  query.value = input.value.trim()
  return reload()
}
function clearSearch() {
  input.value = ''
  return search()
}
function choose(name) {
  category.value = name === '全部' ? '' : name
  return reload()
}
function openFilters() {
  today.value = localDate()
  draft.value = { ...filter.value }
  panel.value = 'filter'
}
function selectFilter(key, value) { draft.value[key] = value }
function remove(key) {
  filter.value[key] = ''
  return reload()
}
function apply() {
  if (invalidDates.value) return
  filter.value = { ...draft.value }
  return reload()
}
function clearAll() {
  category.value = ''
  filter.value = defaults()
  return clearSearch()
}
function open(item) {
  navigatePortal('/pages/info/detail?id=' + item.id)
}
function updateStats({ id, stats }) {
  const changed = typeof stats.interaction_enabled === 'boolean' && stats.interaction_enabled !== interactionEnabled.value
  setInteraction(stats.interaction_enabled)
  if (changed) return reset()
  const item = feed.items.find(row => String(row.id) === String(id))
  if (!item) return
  if (filter.value.read === 'unread') {
    feed.items.splice(feed.items.indexOf(item), 1)
    total.value = Math.max(0, total.value - 1)
    if (!feed.items.length && feed.hasMore) loadMore()
  } else Object.assign(item, stats, { is_read: true })
}
let owner, hasShown = false
onLoad(() => {
  owner = getToken()
  uni.$on?.('info:read', updateStats)
  return loadMore()
})
onUnmounted(() => uni.$off?.('info:read', updateStats))
onShow(async () => {
  if (owner !== getToken()) {
    owner = getToken()
    return clearAll()
  }
  if (!hasShown) { hasShown = true; return }
  if (supportsSync && defaultFeed()) return refreshHead()
  const token = owner
  try {
    const data = await api.infoPosts({ discovery: 1, count_only: 1 })
    if (token !== owner || typeof data.interaction_enabled !== 'boolean' || data.interaction_enabled === interactionEnabled.value) return
    setInteraction(data.interaction_enabled)
    return reset()
  } catch { /* 列表下次刷新时会重新读取互动配置。 */ }
})
onReachBottom(() => { if (!feed.error) return loadMore() })
onPullDownRefresh(async () => {
  forceRefresh = true
  try { await reset() }
  finally { forceRefresh = false; uni.stopPullDownRefresh() }
})
const motion = usePortalMotion('/pages/info/index')
</script>

<style scoped>
.discovery-top { position:sticky; top:0; z-index:8; background:var(--bg); padding:9px var(--ui-gutter) 0 }
.search-box,.category-line,.pin-row,.info-record,.feed-heading,.byline,.facets,.options,.date-range,.filter-actions { display:flex; align-items:center; gap:8px }
.search-box { background:var(--surface); border:1px solid var(--line); border-radius:var(--radius-md); padding:0 11px; height:var(--ui-target) }
.magnify { width:12px; height:12px; border-radius:50%; border:1.5px solid var(--muted); position:relative; margin-right:3px }
.magnify::after { content:''; width:6px; height:1.5px; background:var(--muted); position:absolute; bottom:-2px; right:-4px; transform:rotate(45deg) }
.search-box .search-input { flex:1; min-width:0; font-size:14px; color:var(--text) }
.search-action,.filter-button,.clear { font-size:14px; padding:10px 4px;min-width:36px;text-align:center; color:var(--accent-text); font-weight:500 }
.clear { color:var(--muted) }
.category-line { padding-top:5px }
.categories { flex:1; min-width:0; width:0; white-space:nowrap }
.category { display:inline-block; margin-right:17px; font-size:14px; line-height:var(--ui-target); border-bottom:3px solid transparent; color:var(--muted) }
.category.chosen { border-color:var(--accent); font-weight:700; color:var(--accent-text) }
.all-cats { font-size:20px; padding:0 4px 5px 10px; border-left:1px solid var(--line) }
.disclosure .card.spotlight { padding:0; position:relative; overflow:hidden }
.pin-row { padding:12px }
.pin-label,.feature-label,.facet,.hit { color:var(--accent-text); background:var(--welcome-tint); border-radius:var(--radius-sm); font-size:12px; padding:4px 7px; flex:none }
.tag-row { display:flex; flex-wrap:wrap; gap:6px; margin-top:8px }
.tag-chip { font-size:12px; line-height:1.6; color:var(--accent-text); background:var(--welcome-tint); border:1px solid var(--line); border-radius:999px; padding:1px 10px; white-space:nowrap }
.pin-label { color:var(--expense-color) }
.feature-image { width:100%; height:44vw; max-height:240px; display:block; object-fit:cover }
.feature-copy { padding:12px 14px }
.feature-label { margin-right:6px }
.feature-label.floating { position:absolute; left:10px; top:10px; background:var(--overlay) }
.pin-body,.item-body { flex:1; min-width:0 }
.disclosure .title,.info-summary { display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; overflow-wrap:anywhere; line-height:1.5; font-size:15px; margin:0 }
.feature-copy .title { font-size:16px }
.seen .title { color:var(--muted); font-weight:500 }
.byline { flex-wrap:wrap; row-gap:4px; margin-top:6px; color:var(--muted); font-size:12px }
.source { margin-right:auto; max-width:100%; overflow:hidden; white-space:nowrap; text-overflow:ellipsis }
.feed-heading { margin:6px 16px 0; font-weight:650; justify-content:space-between; font-size:16px }
.facets { flex-wrap:wrap; padding:4px 14px }
.facet { max-width:100%; overflow-wrap:anywhere }
.disclosure .card.articles { padding:0 14px; margin-top:5px }
.info-record { padding:14px 0; gap:12px }
.info-record + .info-record { border-top:1px solid var(--line) }
.info-summary { margin-top:4px; font-size:13px; color:var(--muted) }
.hit { padding:0; font-size:inherit; font-weight:700 }
.thumb { width:22vw; height:18vw; max-width:98px; max-height:80px; border-radius:var(--radius-sm); flex:none; object-fit:cover }
.info-empty,.info-list-footer { text-align:center; padding:18px; font-size:13px }
.info-empty .btn { margin:14px auto 0 }
.info-load-more { margin:4px auto; font-size:13px; color:var(--accent-text); background:transparent }
.info-load-more::after { border:0 }
.sheet-shade { position:fixed; inset:0; z-index:50; display:flex; align-items:flex-end; background:var(--dialog-backdrop) }
.sheet-backdrop { position:absolute; inset:0 }
.discovery-sheet { position:relative; width:100%; box-sizing:border-box; padding:12px 16px calc(16px + env(safe-area-inset-bottom)); border-radius:var(--radius-lg) var(--radius-lg) 0 0; background:var(--overlay) }
.discovery-sheet .feed-heading { margin:0 0 6px }
.sheet-body { max-height:60vh }
.group-title { font-size:14px; font-weight:600; margin:14px 0 8px }
.options { flex-wrap:wrap }
.pill-option { display:block; flex:auto; padding:9px 12px; text-align:center; border:1px solid var(--line); border-radius:var(--radius-sm); font-size:14px; background:var(--surface-tint) }
.pill-option.chosen { border-color:var(--accent); color:var(--accent-text); background:var(--welcome-tint) }
.date-range { margin:10px 0; justify-content:space-around; font-size:13px }
.date-range .pill-option { padding-inline:6px }
.filter-actions { margin-top:16px }
.filter-actions .btn { flex:2; margin:0 }
.filter-actions .btn--secondary { flex:1 }
@media(max-width:350px){ .byline { font-size:11px; gap:5px } .category { margin-right:12px } .info-record { gap:8px } }
</style>
