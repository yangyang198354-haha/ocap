<!-- MOD-122：个人资料页（自 Me.vue 原 29-47、160-194 行迁移）；保存后刷新 auth.me 使右上角昵称即时更新（AC-212-05）
     MOD-163：控件垂直对齐（REQ-FUNC-255）、签名档（REQ-FUNC-263）、实名展示开关（REQ-FUNC-262）、头像 5 MB（MOD-156）
     MOD-178：绑定手机/设置密码/邮箱验证/账号注销收敛为本页 Tab，不再直接出现在右上角下拉菜单 -->
<template>
  <div class="page">
    <PersonalNav v-if="!mobile && !overview" />
    <div v-if="mobile" class="account-phone">
      <component v-if="activeTab!=='profile'" :is="panes[activeTab]" />
      <p v-else-if="loading" role="status">资料加载中…</p>
      <p v-else-if="failure" class="card" role="alert">{{ failure }} <el-button @click="loadProfile">重试</el-button></p>
      <form v-else class="card editor" @submit.prevent="saveProfile">
        <div class="portrait">
          <img :src="covers[profileTheme.current]" alt="">
          <el-upload :show-file-list="false" :http-request="startCrop" :before-upload="checkAvatar" :disabled="avatarUploading" accept=".jpg,.jpeg,.png">
            <AuthImage :src="profile.avatar_url" alt="更换头像" :size="64" />
            <strong>{{ avatarUploading?'上传中…':'更换头像' }}</strong>
          </el-upload>
        </div>
        <el-button v-if="profile.avatar_url" link :disabled="avatarUploading" @click="resetAvatar">恢复默认头像</el-button>
        <label>昵称<el-input v-model="profile.nickname" maxlength="30" placeholder="昵称" /></label>
        <label>性别
          <el-select v-model="profile.gender" aria-label="性别">
            <el-option v-for="(label,i) in ['未填写','男','女']" :key="i" :label="label" :value="i" />
          </el-select>
        </label>
        <label>生日（选填）<input type="date" v-model="profile.birthday"></label>
        <label>个性签名<el-input v-model="profile.signature" type="textarea" :rows="3" maxlength="100" show-word-limit placeholder="写一句个性签名吧" /></label>
        <div class="community-line">实名展示<el-switch v-model="profile.real_name_visible" aria-label="实名展示" :disabled="!canShowRealName" /></div>
        <small>{{ !canShowRealName?'仅已验证产权业主可设置':profile.real_name_visible?'主页将展示实名 '+(profile.real_name || ''):'主页仅展示昵称' }}。手机号、邮箱和生日不会显示在公开名片上。</small>
        <el-button type="primary" native-type="submit" :disabled="avatarUploading" :loading="saving">保存修改</el-button>
      </form>
    </div>
    <div v-else-if="overview" class="profile-overview">
      <aside>
        <section class="profile-panel profile-id">
          <img class="profile-cover" :src="covers[profileTheme.current]" alt="" />
          <AuthImage :src="profile.avatar_url" alt="我的头像" :size="88" />
          <h1>{{ profile.nickname || '个人中心' }}</h1>
          <div v-if="profile.maple_id">红枫号 {{ profile.maple_id }}</div>
          <span class="identity">{{ auth.identitySummary.label }}</span>
          <router-link v-if="profile.id && !profile.phone" to="/me/phone">绑定手机号 ›</router-link>
          <button class="bio" @click="router.push('/me/profile?edit=1')">{{ profile.signature || '写一句个性签名 ›' }}</button>
          <el-button :disabled="!profile.id" @click="openMyProfile">预览主页 ↗</el-button>
        </section>
        <section class="profile-panel">
          <h2>我的家</h2>
          <InviteButton />
          <router-link v-for="item in homeLinks" :key="item.key" :to="item.to" class="profile-entry"><PersonalIcon :name="item.key" />{{ item.label }}<span>›</span></router-link>
        </section>
      </aside>
      <div>
        <section class="profile-panel">
          <h2 class="profile-entry"><PersonalIcon name="user" />个人资料 <el-button link type="primary" @click="router.push('/me/profile?edit=1')">编辑资料 ›</el-button></h2>
          <button v-for="[label,value] in fields" :key="label" class="field" @click="router.push('/me/profile?edit=1')">
            {{ label }}<span>{{ value || '未填写' }}</span><span>›</span>
          </button>
        </section>
        <section class="profile-panel">
          <h2>账号安全</h2>
          <router-link to="/me/phone">绑定手机<span>{{ profile.phone || '未绑定' }} ›</span></router-link>
          <router-link to="/me/email">邮箱验证<span>{{ profile.email || '未填写' }} ›</span></router-link>
          <router-link to="/me/password">设置密码<span>›</span></router-link>
          <router-link class="profile-entry" to="/me/privacy"><PersonalIcon name="lock" />{{ PORTAL_USER_TITLES.privacy }}<span>›</span></router-link>
          <router-link to="/me/cancel">账号注销<span>›</span></router-link>
        </section>
        <section class="profile-panel">
          <h2>偏好设置</h2>
          <router-link class="profile-entry" to="/me/settings"><PersonalIcon name="paint" />主题外观<span>›</span></router-link>
        </section>
      </div>
    </div>
    <template v-else>
    <PageHead v-if="activeTab==='profile'" title="个人资料">
      <router-link v-if="wide" to="/me/profile">返回个人中心 ›</router-link>
    </PageHead>
      <el-tabs v-model="activeTab" class="me-account-tabs" :class="{ 'profile-focused': wide && activeTab==='profile' }" @tab-change="onTabChange">
        <el-tab-pane label="个人资料" name="profile">
          <div v-if="!wide" class="mobile-profile-banner">
            <img :src="covers[profileTheme.current]" alt="" />
            <strong>{{ profile.nickname || '个人中心' }}</strong>
          </div>
          <div class="profile-edit-layout">
          <div class="personal-stack">
          <div class="card">
            <h2 class="title">编辑资料</h2>
            <div class="row profile-row">
              <el-input v-model="profile.nickname" aria-label="昵称" maxlength="30" placeholder="昵称" style="width: 240px" />
              <el-select v-model="profile.gender" placeholder="性别" clearable style="width: 120px">
                <el-option label="未知" :value="0" /><el-option label="男" :value="1" /><el-option label="女" :value="2" />
              </el-select>
              <el-date-picker v-model="profile.birthday" type="date" value-format="YYYY-MM-DD" placeholder="生日（选填）" style="width: 180px" />
              <el-button v-if="!wide" type="primary" @click="saveProfile">保存</el-button>
            </div>
            <p class="muted" style="margin-top: 10px">手机号：{{ profile.phone || '未绑定' }}；邮箱：{{ profile.email || '未填写' }}</p>
            <div class="row" style="margin-top: 8px">
              <AuthImage :src="profile.avatar_url" alt="默认头像" :size="64" />
              <el-upload :show-file-list="false" :http-request="startCrop" :before-upload="checkAvatar" :disabled="avatarUploading" accept=".jpg,.jpeg,.png">
                <el-button :loading="avatarUploading">{{ avatarUploading ? '处理并上传中' : '更换头像' }}</el-button>
              </el-upload>
              <el-button v-if="profile.avatar_url" link :disabled="avatarUploading" @click="resetAvatar">恢复默认头像</el-button>
              <span class="muted">jpg/png，自动优化至最大 512×512，处理后不超过 5 MB</span>
            </div>
          </div>

          <div class="card">
            <h2 class="title">签名档</h2>
            <el-input v-model="profile.signature" type="textarea" :rows="3" maxlength="100" show-word-limit
                      placeholder="写一句自我介绍（不超过 100 字）" />
            <div class="row" style="margin-top: 10px">
              <el-button v-if="!wide" type="primary" @click="saveSignature">保存签名档</el-button>
              <template v-else>
                <el-button type="primary" @click="saveProfile">保存修改</el-button>
                <el-button @click="loadProfile">撤销修改</el-button>
              </template>
              <el-button link type="primary" @click="openMyProfile">查看我的主页</el-button>
            </div>
          </div>

          <SignatureManager />
          <div class="card">
            <h2 class="title">实名展示</h2>
            <div class="row">
              <el-switch v-model="profile.real_name_visible" :disabled="!canShowRealName" @change="saveRealNameVisible" />
              <span v-if="canShowRealName" class="muted">
                {{ profile.real_name_visible ? `主页将展示实名：${profile.real_name || '（暂未获取到姓名）'}` : '主页仅展示昵称' }}
              </span>
              <span v-else class="muted">仅已验证产权业主可设置</span>
            </div>
          </div>
          </div>
          <aside class="personal-stack profile-preview">
            <h2>公开名片预览</h2>
            <section class="personal-panel profile-id">
              <PropertyScene />
              <AuthImage :src="profile.avatar_url" alt="名片头像" :size="88" />
              <h2>{{ profile.nickname || '未填写昵称' }}</h2>
              <span class="identity">{{ auth.identitySummary.label }}</span>
              <p v-if="canShowRealName && profile.real_name_visible">{{ profile.real_name }}</p>
              <p v-if="profile.signature?.trim()" class="preview-signature">{{ profile.signature }}</p>
            </section>
            <small class="muted">手机号、邮箱和生日不会显示在公开名片上。</small>
            <div class="personal-panel personal-stack">
              <router-link to="/me/phone" class="community-line">手机号码<span>{{ profile.phone?'已绑定':'去绑定' }} ›</span></router-link>
              <router-link to="/me/email" class="community-line">电子邮箱<span>{{ profile.email?'已绑定':'去绑定' }} ›</span></router-link>
            </div>
          </aside>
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
    </template>
    <AvatarCrop v-if="cropFile" :file="cropFile" @cancel="cropFile=null" @accept="useCrop" />
  </div>
</template>

<script setup>
import PersonalIcon from '@/portal/parts/PersonalIcon.vue'
import InviteButton from '@/portal/InviteButton.vue'
import { useThemeStore } from '@/theme/store'
import neonCover from '../../../../miniprogram/static/me/neon.jpg'
import bentoCover from '../../../../miniprogram/static/me/bento.jpg'
import terminalCover from '../../../../miniprogram/static/me/terminal.jpg'
import PersonalNav from '../parts/PersonalNav.vue'
import PropertyScene from '../parts/PropertyScene.vue'
import AvatarCrop from './AvatarCrop.vue'
import PageHead from '@/shared/PageHead.vue'
import { inject, computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useIsWide } from '@/layout/useBreakpoint'
import { PORTAL_USER_MENU, PORTAL_USER_TITLES } from '@/layout/menus'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useAvatarEditor } from './useAvatarEditor'
import { meApi } from '@/shared/api'
import { useAuthStore } from '@/stores/auth'
import { errorText } from '@/shared/format'
import AuthImage from '../parts/AuthImage.vue'
import { useProfile } from './useProfile'
import MePhone from './MePhone.vue'
import MePassword from './MePassword.vue'
import MeEmail from './MeEmail.vue'
import MeCancel from './MeCancel.vue'
import SignatureManager from '../SignatureManager.vue'

const covers = { neon: neonCover, bento: bentoCover, terminal: terminalCover }
const profileTheme = useThemeStore()
const props = defineProps({ initialTab: { type: String, default: 'profile' } })

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()
const mobile = inject('mobileAccount', ref(false))
const panes = {phone:MePhone,password:MePassword,email:MeEmail,cancel:MeCancel}
const saving = ref(false)
const { profile, loadProfile, loading, failure } = useProfile()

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
watch(() => route.query.edit, () => {
  if (route.path === '/me/profile') loadProfile()
})
const overview = computed(() => wide.value && activeTab.value === 'profile' && route.query.edit !== '1')
const homeLinks = PORTAL_USER_MENU.filter(item => ['me.units','me.appeal','me.applications'].includes(item.key))
  .map(item => ({...item, to: ({'me.appeal':'/units/pick?guide=1','me.applications':'/units/applications?tab=linked'})[item.key] || item.to}))
const fields = computed(() => [
  ['昵称',profile.nickname], ['性别',['未填写','男','女'][profile.gender]],
  ['生日',profile.birthday], ['个性签名',profile.signature]
])
const { cropFile, avatarUploading, startCrop, useCrop, checkAvatar } = useAvatarEditor(url => { profile.avatar_url = url })

watch(() => props.initialTab, (name) => {
  if (TAB_PATHS[name]) activeTab.value = name
})

function onTabChange(name) {
  const target = TAB_PATHS[name]
  if (target && target !== route.path) {
    router.push(target)
  }
}

// AC-271-03：由后端按有效产权认证判定，避免业委会成员因最高身份为职务而被误禁用
const canShowRealName = computed(() => Boolean(profile.can_show_real_name))

onMounted(() => { if (!mobile.value || activeTab.value==='profile') loadProfile() })
watch([mobile,activeTab], ([phone,tab],[wasPhone,oldTab]) => {
  if (wasPhone && oldTab!=='profile' && (!phone || tab==='profile')) loadProfile()
})

async function saveProfile() {
  if (saving.value || (mobile.value && avatarUploading.value)) return
  saving.value = true
  try {
    const changes = { nickname: profile.nickname, gender: profile.gender, birthday: profile.birthday || null }
    if (mobile.value && canShowRealName.value) changes.real_name_visible = !!profile.real_name_visible
    if (wide.value || mobile.value) changes.signature = profile.signature || ''
    const updated = await meApi.updateProfile(changes)
    for (const key of Object.keys(changes)) profile[key] = updated?.[key] ?? changes[key]
    ElMessage.success('已保存')
    await auth.fetchMe().catch(() => null)
  } catch (e) {
    ElMessage.error(errorText(e))
  } finally { saving.value=false }
}

async function saveSignature() {
  try {
    await meApi.updateProfile({ signature: profile.signature || '' })
    ElMessage.success('签名档已保存')
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

async function saveRealNameVisible(value) {
  try {
    await meApi.updateProfile({ real_name_visible: Boolean(value) })
    ElMessage.success('已保存')
  } catch (e) {
    profile.real_name_visible = !value
    ElMessage.error(errorText(e))
  }
}

function openMyProfile() {
  if (profile.id) router.push(`/users/${profile.id}/profile`)
}

async function resetAvatar() {
  try {
    await ElMessageBox.confirm('确认移除当前头像并恢复默认头像？','恢复默认头像')
  } catch { return }
  avatarUploading.value = true
  try {
    await meApi.updateProfile({ avatar_attachment_id:null })
    profile.avatar_url = null
    await auth.fetchMe().catch(() => null)
  } catch(e) { ElMessage.error(errorText(e)) }
  finally { avatarUploading.value = false }
}

</script>

<style scoped>
.profile-row { align-items: center; gap: 8px; flex-wrap: wrap; }
.profile-row :deep(.el-input__wrapper),
.profile-row :deep(.el-select__wrapper) { min-height: 32px; }
/* 子页自带 .page 内边距，嵌入 Tab 后去掉，避免双层留白 */
.me-account-tabs :deep(.el-tab-pane > .page) { padding: 0; margin: 0; max-width: none; }
.profile-overview { display:grid; grid-template-columns:minmax(280px,32%) minmax(0,1fr); gap:22px }
.profile-panel { padding:22px 26px; background:var(--panel-bg); border:1px solid var(--panel-edge); border-radius:var(--panel-radius); box-shadow:var(--panel-shadow); margin-bottom:18px; overflow:hidden; overflow-wrap:anywhere }
.profile-panel h2 { display:flex; justify-content:space-between; align-items:center; font-size:18px; margin:0 0 10px }
.profile-panel a,.field,.bio { box-sizing:border-box; display:flex; align-items:center; justify-content:space-between; background:none; border:0; border-top:1px solid var(--line); padding:14px 0; width:100%; font:inherit; cursor:pointer; color:var(--text); text-decoration:none }
.profile-panel .profile-entry { justify-content:flex-start; gap:12px }
.profile-entry > :last-child { margin-left:auto }
.profile-panel a span,.field span { color:var(--muted) }
.profile-panel a:hover,.field:hover,.bio:hover { color:var(--accent-text) }
.field { display:grid; grid-template-columns:32% 1fr auto; text-align:left; gap:12px }
.profile-id { text-align:center }
.mobile-profile-banner { position:relative; isolation:isolate; overflow:hidden; display:flex; align-items:center; min-height:112px; margin-bottom:16px; padding:18px; border-radius:var(--panel-radius); background:var(--sky) }
.mobile-profile-banner img { position:absolute; inset:0; width:100%; height:100%; object-fit:cover; z-index:-1; mask-image:linear-gradient(90deg,transparent,black 70%) }
.mobile-profile-banner strong { max-width:55%; font-size:20px; overflow-wrap:anywhere }
.profile-cover { height:130px; margin:-22px -26px -46px; display:block; width:calc(100% + 52px); max-width:none; object-fit:cover }
.profile-id :deep(img:not(.profile-cover)) { border-radius:50%; border:4px solid var(--surface); background:var(--surface) }
.profile-id h1 { font-size:24px; margin:6px 0 }
.profile-id a,.bio { justify-content:center; font-size:14px }
.profile-id a { border:0; color:var(--accent-text) }
.identity { display:inline-block; padding:4px 10px; font-size:13px; background:var(--tint); color:var(--accent-text); border-radius:var(--radius-sm) }
.bio { margin:14px auto 4px; white-space:pre-wrap }
</style>

<style scoped>
.editor,.editor label { display:grid; gap:14px; grid-template-columns:minmax(0,1fr) }
.editor label { gap:7px }
.editor small { color:var(--muted); line-height:1.6 }
.editor input[type=date] { min-width:0; width:100%; box-sizing:border-box; background:var(--surface); color:var(--text); font:inherit; border:1px solid var(--line); padding:10px; border-radius:var(--radius-sm) }
.portrait { position:relative; isolation:isolate; padding:16px; border-radius:var(--radius-md); overflow:hidden }
.portrait > img { position:absolute; inset:0; width:100%; height:100%; object-fit:cover; z-index:-1 }
.portrait strong { background:var(--surface); border-radius:var(--radius-btn); padding:8px 12px; margin-left:12px }
.account-phone :deep(.page) { padding:0 }
.account-phone :deep(.row) { display:grid; grid-template-columns:minmax(0,1fr); gap:10px }
.account-phone :deep(.el-input) { max-width:none !important }
.account-phone :deep(.el-button),.account-phone :deep(.el-input__wrapper),.account-phone :deep(.el-select__wrapper) { min-height:44px; margin-left:0 }
.account-phone :deep(.card) { overflow-wrap:anywhere }
</style>
