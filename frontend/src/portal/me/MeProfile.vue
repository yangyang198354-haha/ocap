<!-- MOD-122：个人资料页（自 Me.vue 原 29-47、160-194 行迁移）；保存后刷新 auth.me 使右上角昵称即时更新（AC-212-05）
     MOD-163：控件垂直对齐（REQ-FUNC-255）、签名档（REQ-FUNC-263）、实名展示开关（REQ-FUNC-262）、头像 5 MB（MOD-156）
     MOD-178：绑定手机/设置密码/邮箱验证/账号注销收敛为本页 Tab，不再直接出现在右上角下拉菜单 -->
<template>
  <div class="page">
    <div v-if="overview" class="profile-overview">
      <aside>
        <section class="profile-panel profile-id">
          <div class="profile-cover"></div>
          <AuthImage :src="profile.avatar_url" alt="我的头像" :size="88" />
          <h1>{{ profile.nickname || '个人中心' }}</h1>
          <span class="identity">{{ auth.identitySummary.label }}</span>
          <router-link v-if="profile.id && !profile.phone" to="/me/phone">绑定手机号 ›</router-link>
          <button class="bio" @click="editing = true">{{ profile.signature || '写一句个性签名 ›' }}</button>
          <el-button :disabled="!profile.id" @click="openMyProfile">预览主页 ↗</el-button>
        </section>
        <section class="profile-panel">
          <h2>我的家</h2>
          <router-link v-for="item in homeLinks" :key="item.key" :to="item.to">{{ item.label }}<span>›</span></router-link>
        </section>
      </aside>
      <div>
        <section class="profile-panel">
          <h2>个人资料 <el-button link type="primary" @click="editing = true">编辑资料 ›</el-button></h2>
          <button v-for="[label,value] in fields" :key="label" class="field" @click="editing = true">
            {{ label }}<span>{{ value || '未填写' }}</span><span>›</span>
          </button>
        </section>
        <section class="profile-panel">
          <h2>账号安全</h2>
          <router-link to="/me/phone">绑定手机<span>{{ profile.phone || '未绑定' }} ›</span></router-link>
          <router-link to="/me/email">邮箱验证<span>{{ profile.email || '未填写' }} ›</span></router-link>
          <router-link to="/me/password">设置密码<span>›</span></router-link>
          <router-link to="/me/privacy">隐私保护<span>›</span></router-link>
          <router-link to="/me/cancel">账号注销<span>›</span></router-link>
        </section>
        <section class="profile-panel">
          <h2>偏好设置</h2>
          <router-link to="/me/settings">主题外观<span>›</span></router-link>
        </section>
      </div>
    </div>
    <PageHead v-else title="个人资料" />
    <component :is="overview ? ElDrawer : 'div'" v-bind="overview ? { modelValue: editing, title:'编辑资料', size:'min(640px, 94vw)', appendToBody:true } : {}"
               @close="closeEditor">
      <el-tabs v-model="activeTab" class="me-account-tabs" @tab-change="onTabChange">
        <el-tab-pane label="个人资料" name="profile">
          <div class="card">
            <div class="row profile-row">
              <el-input v-model="profile.nickname" placeholder="昵称" style="width: 240px" />
              <el-select v-model="profile.gender" placeholder="性别" clearable style="width: 120px">
                <el-option label="未知" :value="0" /><el-option label="男" :value="1" /><el-option label="女" :value="2" />
              </el-select>
              <el-date-picker v-model="profile.birthday" type="date" value-format="YYYY-MM-DD" placeholder="生日（选填）" style="width: 180px" />
              <el-button type="primary" @click="saveProfile">保存</el-button>
            </div>
            <p class="muted" style="margin-top: 10px">手机号：{{ profile.phone || '未绑定' }}；邮箱：{{ profile.email || '未填写' }}</p>
            <div class="row" style="margin-top: 8px">
              <AuthImage :src="profile.avatar_url" alt="默认头像" :size="64" />
              <el-upload :show-file-list="false" :http-request="uploadAvatar" :before-upload="checkAvatar" :disabled="avatarUploading" accept=".jpg,.jpeg,.png">
                <el-button :loading="avatarUploading">{{ avatarUploading ? '处理并上传中' : '更换头像' }}</el-button>
              </el-upload>
              <span class="muted">jpg/png，自动优化至最大 512×512，处理后不超过 5 MB</span>
            </div>
          </div>

          <div class="card">
            <h2 class="title">签名档</h2>
            <el-input v-model="profile.signature" type="textarea" :rows="3" maxlength="100" show-word-limit
                      placeholder="写一句自我介绍（不超过 100 字）" />
            <div class="row" style="margin-top: 10px">
              <el-button type="primary" @click="saveSignature">保存签名档</el-button>
              <el-button link type="primary" @click="openMyProfile">查看我的主页</el-button>
            </div>
          </div>

          <SignatureManager />
          <div class="card">
            <h2 class="title">实名展示</h2>
            <div class="row">
              <el-switch v-model="profile.real_name_visible" :disabled="!canShowRealName" @change="saveRealNameVisible" />
              <span v-if="canShowRealName" class="muted">
                {{ profile.real_name_visible ? `主页将展示实名：${profile.real_name || '（未取到清册姓名）'}` : '主页仅展示昵称' }}
              </span>
              <span v-else class="muted">仅已验证产权业主可设置</span>
            </div>
          </div>
        </el-tab-pane>

        <el-tab-pane label="绑定手机" name="phone" lazy>
          <MePhone />
        </el-tab-pane>
        <el-tab-pane label="设置密码" name="password" lazy>
          <MePassword />
        </el-tab-pane>
        <el-tab-pane label="邮箱验证" name="email" lazy>
          <MeEmail />
        </el-tab-pane>
        <el-tab-pane label="账号注销" name="cancel" lazy>
          <MeCancel />
        </el-tab-pane>
      </el-tabs>
    </component>
  </div>
</template>

<script setup>
import PageHead from '@/shared/PageHead.vue'
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useIsWide } from '@/layout/useBreakpoint'
import { PORTAL_USER_MENU } from '@/layout/menus'
import { ElDrawer, ElMessage } from 'element-plus'
import { attachmentApi, meApi } from '@/shared/api'
import { useAuthStore } from '@/stores/auth'
import { errorText } from '@/shared/format'
import AuthImage from '../parts/AuthImage.vue'
import { useProfile } from './useProfile'
import MePhone from './MePhone.vue'
import MePassword from './MePassword.vue'
import MeEmail from './MeEmail.vue'
import MeCancel from './MeCancel.vue'
import SignatureManager from '../SignatureManager.vue'

const props = defineProps({ initialTab: { type: String, default: 'profile' } })

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()
const { profile, loadProfile } = useProfile()

// Tab 与地址一一对应，便于深链与浏览器前进后退（旧地址 /me/phone 等继续可用）
const TAB_PATHS = {
  profile: '/me/profile',
  phone: '/me/phone',
  password: '/me/password',
  email: '/me/email',
  cancel: '/me/cancel'
}
const activeTab = ref(TAB_PATHS[props.initialTab] ? props.initialTab : 'profile')
const wide = useIsWide('(min-width: 1100px)')
const editing = ref(false)
const overview = computed(() => wide.value && activeTab.value === 'profile')
const homeLinks = PORTAL_USER_MENU.filter(item => ['me.units','me.appeal','me.applications'].includes(item.key))
const fields = computed(() => [
  ['昵称',profile.nickname], ['性别',['未填写','男','女'][profile.gender]],
  ['生日',profile.birthday], ['个性签名',profile.signature]
])
function closeEditor() {
  editing.value = false
  loadProfile()
}
const avatarUploading = ref(false)

watch(() => props.initialTab, (name) => {
  if (TAB_PATHS[name]) activeTab.value = name
})

function onTabChange(name) {
  const target = TAB_PATHS[name]
  if (target && target !== route.path) {
    editing.value = false
    router.push(target)
  }
}

// AC-271-03：由后端按有效产权认证判定，避免业委会成员因最高身份为职务而被误禁用
const canShowRealName = computed(() => Boolean(profile.can_show_real_name))

onMounted(loadProfile)

async function saveProfile() {
  try {
    Object.assign(profile, await meApi.updateProfile({
      nickname: profile.nickname, gender: profile.gender, birthday: profile.birthday || null
    }))
    ElMessage.success('已保存')
    await auth.fetchMe().catch(() => null)
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

async function saveSignature() {
  try {
    Object.assign(profile, await meApi.updateProfile({ signature: profile.signature || '' }))
    ElMessage.success('签名档已保存')
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

async function saveRealNameVisible(value) {
  try {
    Object.assign(profile, await meApi.updateProfile({ real_name_visible: Boolean(value) }))
    ElMessage.success('已保存')
  } catch (e) {
    profile.real_name_visible = !value
    ElMessage.error(errorText(e))
  }
}

function openMyProfile() {
  if (profile.id) router.push(`/users/${profile.id}/profile`)
}

// 先校验类型；尺寸与体积在上传前优化，再检查处理后的文件大小。
function checkAvatar(file) {
  const okType = ['image/jpeg', 'image/png'].includes(file.type) || /\.(jpe?g|png)$/i.test(file.name || '')
  if (!okType) {
    ElMessage.error('头像仅支持 jpg/png 格式')
    return false
  }
  return true
}

async function uploadAvatar({ file }) {
  if (avatarUploading.value) return
  avatarUploading.value = true
  try {
    const uploaded = await attachmentApi.upload(file, 'AVATAR')
    await meApi.updateProfile({ avatar_attachment_id: uploaded.id })
    await loadProfile()
    await auth.fetchMe().catch(() => null)
    ElMessage.success('头像已更新')
  } catch (e) {
    ElMessage.error(errorText(e))
  } finally {
    avatarUploading.value = false
  }
}
</script>

<style scoped>
.profile-row { align-items: center; gap: 8px; flex-wrap: wrap; }
.profile-row :deep(.el-input__wrapper),
.profile-row :deep(.el-select__wrapper) { min-height: 32px; }
/* 子页自带 .page 内边距，嵌入 Tab 后去掉，避免双层留白 */
.me-account-tabs :deep(.el-tab-pane > .page) { padding: 0; margin: 0; max-width: none; }
.profile-overview { display:grid; grid-template-columns:minmax(280px,32%) minmax(0,1fr); gap:22px; max-width:1370px; margin:auto }
.profile-panel { padding:22px 26px; background:var(--panel-bg); border:1px solid var(--panel-edge); border-radius:var(--panel-radius); box-shadow:var(--panel-shadow); margin-bottom:18px; overflow:hidden; overflow-wrap:anywhere }
.profile-panel h2 { display:flex; justify-content:space-between; align-items:center; font-size:18px; margin:0 0 10px }
.profile-panel a,.field,.bio { box-sizing:border-box; display:flex; align-items:center; justify-content:space-between; background:none; border:0; border-top:1px solid var(--line); padding:14px 0; width:100%; font:inherit; cursor:pointer; color:var(--text); text-decoration:none }
.profile-panel a span,.field span { color:var(--muted) }
.profile-panel a:hover,.field:hover,.bio:hover { color:var(--accent-text) }
.field { display:grid; grid-template-columns:32% 1fr auto; text-align:left; gap:12px }
.profile-id { text-align:center }
.profile-cover { height:130px; margin:-22px -26px -46px; background:linear-gradient(100deg,var(--tint),transparent),url('@/brand/art/aurora-layers/landscape.png') center/cover }
.profile-id :deep(img) { border-radius:50%; border:4px solid var(--surface); background:var(--surface) }
.profile-id h1 { font-size:24px; margin:6px 0 }
.profile-id a,.bio { justify-content:center; font-size:14px }
.profile-id a { border:0; color:var(--accent-text) }
.identity { display:inline-block; padding:4px 10px; font-size:13px; background:var(--tint); color:var(--accent-text); border-radius:var(--radius-sm) }
.bio { margin:14px auto 4px; white-space:pre-wrap }
</style>
