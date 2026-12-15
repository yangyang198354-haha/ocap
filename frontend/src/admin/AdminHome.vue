<template>
  <div class="page admin-home">
    <PageHead title="管理主页" sr-only />
    <div class="dashboard">
      <CityBanner :name="name" admin>赛博@红枫岭 · 管理后台</CityBanner>
      <section class="panel">
        <h2 class="panel-heading"><UiIcon name="doc" />信息公开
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
      <section class="panel">
        <h2 class="panel-heading"><UiIcon name="chart" />社区概览</h2>
        <div class="stats">
          <div v-for="entry in stats" :key="entry.key">
            <router-link :to="entry.path">{{ entry.label }} ›
              <strong>{{ data[entry.key]?.count ?? '—' }}</strong>
            </router-link>
            <button v-if="failed[entry.key]" class="retry" @click="load(entry.key)">重新加载</button>
          </div>
        </div>
      </section>
      <section v-for="group in groups" :key="group.label" class="panel">
        <h2 class="panel-heading"><UiIcon :name="group.icon" />{{ group.label }}</h2>
        <router-link v-for="item in group.links" :key="item.to" class="story" :to="item.to">
          <div><strong>{{ item.label }}</strong></div><span aria-hidden="true">›</span>
        </router-link>
      </section>
    </div>
  </div>
</template>
<script setup>
import { onMounted, reactive } from 'vue'
import { admin } from '@/shared/api'
import { formatDateTime } from '@/shared/format'
import { ADMIN_MENU } from '@/layout/menus'
import { readAdminName } from './adminSession'
import CityBanner from '@/layout/CityBanner.vue'
import PageHead from '@/shared/PageHead.vue'
import CoverImage from '@/shared/CoverImage.vue'
import UiIcon from '@/portal/UiIcon.vue'

const name = readAdminName() || '管理员'
const data = reactive({})
const failed = reactive({})
const requests = {
  posts: () => admin.contentPosts({ page_size: 3, status: 'PUBLISHED' }),
  appeals: () => admin.appeals({ page_size: 1, status: 'PENDING' }),
  registry: () => admin.registryUnits({ page_size: 1 }),
  users: () => admin.users({ page_size: 1 })
}
const stats = [
  { key: 'appeals', label: '待审核申诉', path: '/admin/appeals' },
  { key: 'registry', label: '专有部分', path: '/admin/registry' },
  { key: 'users', label: '注册用户', path: '/admin/users/registered' },
  { key: 'posts', label: '已发布内容', path: '/admin/content/posts' }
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
.stats { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:12px; height:calc(100% - 46px) }
.stats>div { background:var(--tint); padding:16px; border-radius:var(--radius-md); display:grid; align-content:center }
.stats a { color:var(--text); font-size:14px }
.stats a:hover { color:var(--accent-text) }
.stats strong { display:block; font-size:clamp(23px,2.1vw,36px); color:var(--accent-text); overflow-wrap:anywhere; margin-top:8px }
.stats>div:first-child strong { color:var(--expense-color) }
</style>
