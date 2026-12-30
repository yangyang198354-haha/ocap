<!-- MOD-162 / IFC-375：他人 profile 页（REQ-FUNC-261/262、REQ-NFUNC-052；字段白名单由后端返回） -->
<template>
  <div class="page">
    <section v-if="mobile" class="public-card card">
      <img class="city" :src="images['../../../miniprogram/static/profile/'+theme.current+'.jpg']" alt="">
      <p v-if="loading" role="status">加载中…</p>
      <p v-else-if="failure" role="alert">{{ failure }} <el-button @click="load">重试</el-button></p>
      <p v-else-if="!profile">用户不存在或已注销</p>
      <template v-else>
        <button v-if="profile.avatar_url" class="photo" aria-label="放大头像" @click="preview=true">
          <AuthImage :src="profile.avatar_url" :size="88" alt="头像" />
        </button>
        <span v-else class="photo">{{ Array.from(profile.nickname?.trim() || '枫')[0] }}</span>
        <h2>{{ profile.nickname || '未设置昵称' }}</h2>
        <el-tag>{{ profile.identity?.label || '游客' }}</el-tag>
        <div v-if="profile.real_name" class="verified">{{ profile.real_name }} <el-tag type="success">✓ 已实名认证</el-tag></div>
        <p v-if="profile.signature?.trim()" class="quote">{{ profile.signature }}</p>
        <el-dialog v-if="preview" v-model="preview" width="92vw" title="头像" align-center>
          <AuthImage :src="profile.avatar_url" alt="头像" :size="440" class="enlarged" />
        </el-dialog>
      </template>
    </section>
    <template v-else>
    <PageHead title="用户主页" />
    <div class="card">
      <el-empty v-if="loading" description="加载中…" />
      <template v-else-if="profile">
        <div class="row profile-head">
          <AuthImage :src="profile.avatar_url" alt="默认头像" :size="72" />
          <div class="profile-meta">
            <h2 class="title profile-name" style="margin: 0">{{ profile.nickname || '未设置昵称' }}</h2>
            <div class="profile-tags">
              <span v-if="profile.real_name" class="real-name">
                实名：{{ profile.real_name }}
                <el-tag class="verified-badge" size="small" type="success" effect="plain">✓ 已实名认证</el-tag>
              </span>
              <el-tag class="identity-tag" size="small" type="info">{{ profile.identity?.label || '游客' }}</el-tag>
            </div>
          </div>
          <el-button v-if="profile.is_self" type="primary" plain @click="$router.push('/me/profile')">编辑资料</el-button>
        </div>
        <div class="signature">
          <p class="muted" style="margin: 0 0 6px">签名档</p>
          <p v-if="profile.signature" class="signature-text">{{ profile.signature }}</p>
          <p v-else class="muted">这个人很懒，什么都没写</p>
        </div>
      </template>
      <el-empty v-else description="用户不存在或已注销" />
    </div>
    </template>
  </div>
</template>

<script setup>
import PageHead from '@/shared/PageHead.vue'
import { inject, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { meApi } from '@/shared/api'
import { errorText } from '@/shared/format'
import AuthImage from './parts/AuthImage.vue'

import { useThemeStore } from '@/theme/store'
const images = import.meta.glob('../../../miniprogram/static/profile/*.jpg',{eager:true,query:'?no-inline',import:'default'})
const mobile = inject('mobileAccount', ref(false))
const theme = useThemeStore()
const failure = ref(''), preview = ref(false)
let version = 0
const route = useRoute()
const profile = ref(null)
const loading = ref(true)

async function load() {
  const current = ++version
  preview.value = false
  failure.value = ''
  loading.value = true
  try {
    const data = await meApi.userProfile(route.params.user_id)
    if (current===version) profile.value=data
  } catch (e) {
    if (current!==version) return
    profile.value = null
    if (!mobile.value) ElMessage.error(errorText(e))
    else if (e.status!==404) failure.value=errorText(e)
  } finally {
    if (current===version) loading.value = false
  }
}

onMounted(load)
watch(() => route.params.user_id, load)
</script>

<style scoped>
.profile-head { align-items: center; gap: 16px; }
.profile-meta { flex: 1; min-width: 0; }
.profile-tags { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 10px; margin-top: 4px; }
.real-name { display: inline-flex; align-items: center; gap: 6px; color: var(--text); font-weight: 650; font-size: 14px; }
.identity-tag { font-weight: 400; }
.signature { margin-top: 20px; border-top: 1px solid var(--line); padding-top: 14px; }
.signature-text { margin: 0; white-space: pre-wrap; word-break: break-word; }
</style>

<style scoped>
.public-card { display:flex; flex-direction:column; align-items:center; overflow:hidden; padding:0 0 32px; text-align:center; overflow-wrap:anywhere }
.city { width:100%; height:clamp(170px,52vw,320px); object-fit:cover }
.photo { display:grid; place-items:center; width:96px; height:96px; background:var(--surface); color:var(--accent-text); border:4px solid var(--surface); border-radius:50%; padding:0; margin-top:-48px; font-size:32px; overflow:hidden }
.public-card h2,.verified,.quote { max-width:90%; margin:16px 0 12px }
.quote { width:80%; padding-top:20px; border-top:1px solid var(--line); line-height:1.75; white-space:pre-wrap }
.enlarged { display:block; margin:auto; max-width:100%; height:auto !important; border-radius:var(--radius-md) }
</style>
