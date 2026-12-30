<template>
  <div class="discovery-top">
  <form role="search" class="search-box" @submit.prevent="apply({ ...filters, q:input.trim() })">
    <span class="magnify" aria-hidden="true" />
    <input v-model="input" type="search" maxlength="80" aria-label="搜索公开信息" placeholder="搜索公告、文章、历史资料" />
    <button v-if="input || filters.q" type="button" aria-label="清空搜索" @click="remove('q')">×</button>
    <button>搜索</button>
  </form>
  <slot />
  </div>
  <InfoCards :items="feed.items.filter(i => i.placement)" :interactive="interactive" :query="filters.q" />
  <div class="feed-heading">
    <strong>{{ filters.q ? '搜索结果' : tag !== '全部' ? tag : facets.length ? '筛选结果' : '最新发布' }}
      <small v-if="filtered && !feed.loading && !feed.error">· {{ total }} 篇</small>
    </strong>
    <button class="refresh" aria-label="刷新列表" :disabled="feed.loading" @click="apply(filters)">刷新</button>
    <button class="filter-open" @click="draft = { ...filters }">筛选{{ facets.length ? ' (' + facets.length + ')' : '' }} ☷</button>
  </div>
  <div v-if="facets.length || filters.q" class="facets">
    <button v-if="filters.q" @click="remove('q')">{{ filters.q }} ×</button>
    <button v-for="part in facets" :key="part.key" @click="remove(part.key)">{{ part.label }} ×</button>
  </div>
  <div v-if="ordinary.length" class="card articles">
    <InfoCards :items="ordinary" :interactive="interactive" :query="filters.q" />
  </div>
  <div v-if="!feed.items.length && !feed.loading && !feed.error" class="card empty">
    <p>{{ filtered ? '未找到相关文章' : '暂无公开信息' }}</p>
    <button v-if="filtered" @click="input = ''; $emit('clear')">查看全部文章</button>
  </div>
  <InfoSheet v-if="draft" title="筛选" @dismiss="draft = null">
    <div v-for="group in groups" :key="group.key" class="group">
      <strong>{{ group.title }}</strong>
      <div class="options">
        <button v-for="[value,label] in group.options" :key="value" :aria-pressed="(draft[group.key] || '') === value"
                @click="draft[group.key] = value">{{ label }}</button>
      </div>
      <div v-if="group.key === 'period' && draft.period === 'custom'" class="dates">
        <input v-model="draft.start" type="date" aria-label="开始日期" :max="draft.end || today" />
        至
        <input v-model="draft.end" type="date" aria-label="结束日期" :min="draft.start" :max="today" />
      </div>
    </div>
    <div class="actions">
      <button @click="draft = { q:filters.q }">重置</button>
      <button :disabled="invalid" @click="apply(draft)">确定{{ preview == null ? '' : '（' + preview + ' 篇）' }}</button>
    </div>
  </InfoSheet>
</template>

<script setup>
import { computed, ref, watch, onDeactivated } from 'vue'
import { infoApi } from '@/shared/api'
import InfoCards from './InfoCards.vue'
import InfoSheet from './InfoSheet.vue'
import { discoveryParams, chinaDate } from './infoDiscovery'

const props = defineProps({ feed:Object, filters:Object, total:Number, tag:String, interactive:Boolean })
const emit = defineEmits(['apply','clear'])
const input = ref(props.filters.q || '')
const draft = ref(null)
const preview = ref(null)
const today = ref(chinaDate())
const year = computed(() => Number(today.value.slice(0,4)))
const ordinary = computed(() => props.feed.items.filter(i => !i.placement))
const groups = computed(() => [
  { key:'period', title:'发布时间', options:[
    ['','不限'], ['7','近 7 天'], ['30','近 30 天'], [String(year.value),'今年'],
    ...[1,2].map(n => [String(year.value - n), (year.value - n) + ' 年']), ['custom','自定义']
  ] },
  ...(props.interactive ? [{ key:'sort', title:'排序方式', options:[['','最新发布'],['read_count','阅读最多'],['comment_count','评论最多']] }] : []),
  { key:'read', title:'阅读状态', options:[['','全部'],['unread','未读'],['read','已读']] }
])
const facets = computed(() => groups.value.filter(g => props.filters[g.key]).map(({key,options}) => ({
  key, label:props.filters[key] === 'custom' ? props.filters.start + ' 至 ' + props.filters.end :
    options.find(([value]) => value === props.filters[key])?.[1]
})))
const filtered = computed(() => props.tag !== '全部' || props.filters.q || facets.value.length)
const invalid = computed(() => draft.value?.period === 'custom' &&
  (!draft.value.start || !draft.value.end || draft.value.start > draft.value.end || draft.value.end > today.value))
function apply(value) {
  draft.value = null
  emit('apply', value)
}
function remove(key) {
  if (key === 'q') input.value = ''
  apply({ ...props.filters, [key]:'' })
}
onDeactivated(() => { draft.value = null })
watch(draft, (value, _, cancel) => {
  preview.value = null
  if (!value || invalid.value) return
  today.value = chinaDate()
  const params = discoveryParams(value, props.tag)
  let active = true
  const timer = setTimeout(async () => {
    try {
      const result = await infoApi.list({ ...params, count_only:1 })
      if (active) preview.value = result.count
    } catch { /* 数量预估失败仍可提交 */ }
  }, 300)
  cancel(() => { active = false; clearTimeout(timer) })
}, { deep:true })
</script>

<style scoped>
button,input { font:inherit; border:0; color:var(--text); background:none; min-width:0 }
button { min-height:40px; padding:0 10px; cursor:pointer; color:var(--accent-text) }
.search-box,.feed-heading,.options,.facets,.dates,.actions { display:flex; align-items:center; gap:8px }
.discovery-top { position:sticky; top:0; z-index:8; margin-inline:-14px; padding:9px 14px 0; background:var(--bg) }
.search-box { background:var(--surface); border:1px solid var(--panel-edge); border-radius:var(--radius-md); padding:2px 6px 2px 15px }
.search-box input { flex:1; font-size:16px; height:40px }
.search-box input::placeholder { font-size:14px; color:var(--muted) }
.search-box input::-webkit-search-cancel-button { display:none }
.feed-heading { justify-content:space-between; margin-bottom:6px; overflow-wrap:anywhere; font-size:16px }
.refresh { margin-left:auto; color:var(--muted) }
.refresh,.filter-open { flex:none; font-size:14px }
.options,.facets { flex-wrap:wrap; margin:8px 0 16px }
.options button,.facets button,.actions button { background:var(--tint); border-radius:var(--radius-btn); font-size:14px; overflow-wrap:anywhere }
.options button { color:var(--text); background:var(--surface); border:1px solid var(--line); padding:0 14px }
.options button[aria-pressed=true],.actions button:last-child { background:var(--accent); color:var(--on-accent,white) }
.actions button { flex:1; min-height:44px }
.actions button:disabled { opacity:.5 }
.dates { margin-bottom:14px }
.dates input { flex:1; width:0; padding:6px 2px; font-size:13px; border:1px solid var(--line) }
.articles { padding:0 14px }
.empty { text-align:center }
.magnify { width:12px; height:12px; border-radius:50%; border:1.5px solid var(--muted); position:relative; margin-right:3px }
.magnify::after { content:''; width:6px; height:1.5px; background:var(--muted); position:absolute; bottom:-2px; right:-4px; transform:rotate(45deg) }
</style>
