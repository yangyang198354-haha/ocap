<template>
  <div class="page admin-home">
    <PageHead title="管理主页" sr-only />
    <div class="dashboard">
      <CityBanner :name="name" admin>赛博红枫 · 管理后台</CityBanner>
      <section class="stats" aria-label="社区概览">
        <AdminStatCard v-for="entry in stats" :key="entry.key" :to="entry.path"
                       :label="entry.label" :value="data[entry.key]?.count" :failed="failed[entry.key]"
                       :attention="entry.key === 'appeals'" @retry="load(entry.key)" />
      </section>
      <section class="panel pending-panel">
        <h2 class="panel-heading"><UiIcon name="task" />待处理事项
          <router-link class="card-link" to="/admin/appeals">产权申诉 ›</router-link>
        </h2>
        <p v-if="failed.appeals" role="alert">待办加载失败，请在上方重试。</p>
        <p v-else-if="!data.appeals?.results?.length" class="empty-note">{{ data.appeals ? '暂无待审核申诉' : '正在加载…' }}</p>
        <div v-for="item in data.appeals?.results" :key="item.id" class="pending-row">
          <span class="pending-icon"><UiIcon name="user" /></span>
          <div>
            <strong>{{ item.applicant?.nickname || '未设置' }} · 产权申诉</strong>
            <small>{{ item.unit?.specific_part || item.unit_id }}　{{ formatDateTime(item.submitted_at) }}</small>
          </div>
          <el-button @click="review = item">审核</el-button>
        </div>
      </section>
      <section class="panel">
        <h2 class="panel-heading"><UiIcon name="home" />快捷操作</h2>
        <div class="shortcuts">
          <router-link v-for="link in shortcuts" :key="link.to" :to="link.to">
            <UiIcon :name="link.icon" />{{ link.name }}
          </router-link>
        </div>
      </section>
      <section class="panel publications">
        <h2 class="panel-heading"><UiIcon name="doc" />最新公开内容
          <router-link class="card-link" to="/admin/content/posts">内容管理 ›</router-link>
        </h2>
        <p v-if="failed.posts" role="status">内容加载失败，<button class="retry" @click="load('posts')">重试</button></p>
        <p v-else-if="!data.posts?.results?.length" class="empty-note">{{ data.posts ? '暂无已发布内容' : '正在加载…' }}</p>
        <router-link v-for="item in data.posts?.results" :key="item.id" class="story" :to="'/admin/content/posts/' + item.id">
          <CoverImage v-if="item.publication?.cover_thumbnail_url || item.publication?.cover_url"
                      :src="item.publication.cover_thumbnail_url || item.publication.cover_url"
                      :crop="item.publication.cover_thumbnail_url ? undefined : item.publication.cover_crop" loading="lazy" />
          <div><strong>{{ item.title }}</strong>
            <small><span>{{ item.has_revision ? '有修订稿' : '已发布' }}</span>{{ formatDateTime(item.published_at) }}</small>
          </div>
          <span aria-hidden="true">›</span>
        </router-link>
      </section>
      <section v-for="group in groups" :key="group.label" class="panel">
        <h2 class="panel-heading"><UiIcon :name="group.icon" />{{ group.label }}</h2>
        <router-link v-for="item in group.links" :key="item.to" class="story" :to="item.to">
          <div><strong>{{ item.label }}</strong></div><span aria-hidden="true">›</span>
        </router-link>
      </section>
    </div>
    <AppealReview v-model="review" @decided="refreshAfterDecision" />
  </div>
</template>
<script setup>
import { onMounted, reactive, ref } from 'vue'
import { admin } from '@/shared/api'
import { formatDateTime } from '@/shared/format'
import { ADMIN_MENU } from '@/layout/menus'
import { readAdminName } from './adminSession'
import AdminStatCard from './components/AdminStatCard.vue'
import AppealReview from './components/AppealReview.vue'
import CityBanner from '@/layout/CityBanner.vue'
import PageHead from '@/shared/PageHead.vue'
import CoverImage from '@/shared/CoverImage.vue'
import UiIcon from '@/portal/UiIcon.vue'

const name = readAdminName() || '管理员'
const review = ref(null)
const shortcuts = [
  { name: '查询清册', icon: 'home', to: '/admin/registry' },
  { name: '管理用户', icon: 'user', to: '/admin/users/registered' },
  { name: '管理公告', icon: 'doc', to: '/admin/content/posts' },
  { name: '服务配置', icon: 'orbit', to: '/admin/cyber/provider-config' }
]
function refreshAfterDecision() {
  delete data.appeals
  load('appeals')
  load('registry')
}
const data = reactive({})
const failed = reactive({})
const requests = {
  posts: () => admin.contentPosts({ page_size: 3, status: 'PUBLISHED' }),
  appeals: () => admin.appeals({ page_size: 3, status: 'PENDING' }),
  registry: () => admin.registryUnits({ page_size: 1 }),
  users: () => admin.users({ page_size: 1 })
}
const stats = [
  { key: 'appeals', label: '待审核申诉', path: '/admin/appeals' },
  { key: 'registry', label: '专有部分', path: '/admin/registry' },
  { key: 'users', label: '注册用户', path: '/admin/users/registered' },
  { key: 'posts', label: '已发布内容', path: '/admin/content/posts?status=PUBLISHED' }
]
const links = key => ADMIN_MENU.find(node => node.key === key).children
const groups = [
  { label: '财务管理', icon: 'wallet', links: links('finance') },
  { label: '赛博管理', icon: 'orbit', links: links('admin.cyber') }
]
async function load(key) {
  failed[key] = false
  try { data[key] = await requests[key]() }
  catch { failed[key] = true }
}
onMounted(() => Object.keys(requests).forEach(load))
</script>
<style scoped>
.stats, .publications { grid-column: 1 / -1 }
.stats, .shortcuts { display: grid; grid-template-columns: repeat(4,minmax(0,1fr)); gap: 14px }
.stats :deep(.admin-stat) { background: var(--admin-panel); border: var(--admin-border); border-radius: var(--admin-radius); box-shadow: var(--admin-shadow); }
.shortcuts { grid-template-columns: repeat(2,minmax(0,1fr)); gap: 10px }
.shortcuts a, .pending-icon { display: flex; align-items: center; gap: 8px; background: var(--admin-tint); border-radius: var(--admin-control); color: var(--text); padding: 15px 10px; font-size: 14px }
.shortcuts a:hover { color: var(--accent-text); }
.shortcuts svg, .pending-icon { color: var(--accent-text); }
.pending-row { display: grid; grid-template-columns: auto minmax(0,1fr) auto; align-items: center; gap: 12px; padding: 12px 0; overflow-wrap: anywhere }
.pending-row + .pending-row { border-top: 1px solid var(--line) }
.pending-icon { padding: 10px; border-radius: 50% }
.pending-row small { display: block; margin-top: 4px; color: var(--muted); }
@container (max-width: 840px) {
  .stats { grid-template-columns: repeat(2,minmax(0,1fr)); gap: 10px }
}
@container (max-width: 480px) {
  .pending-row { grid-template-columns: minmax(0,1fr) auto }
  .pending-icon { display: none }
  .shortcuts a { padding: 12px 8px; gap: 4px }
}
</style>
