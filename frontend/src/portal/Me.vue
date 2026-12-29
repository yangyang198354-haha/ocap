<template>
  <div class="page phone-me">
    <h1 class="sr-only">我的</h1>
    <section class="nameplate">
      <div class="portrait">
        <img class="sky" :src="art(theme.current + '.jpg')" alt="" />
        <el-upload class="avatar-picker" :show-file-list="false" :http-request="startCrop" :before-upload="checkAvatar"
                   :disabled="avatarUploading" accept=".jpg,.jpeg,.png">
          <div class="avatar" aria-label="更换头像">
            <AuthImage v-if="profile.avatar_url" :src="profile.avatar_url" :size="56" alt="我的头像" />
            <img v-else :src="defaultAvatar" width="56" height="56" alt="默认头像" />
            <span class="camera" aria-hidden="true">{{ avatarUploading ? '…' : '' }}</span>
          </div>
        </el-upload>
        <div class="who">
          <router-link to="/me/profile" aria-label="编辑个人资料">
            <strong>{{ profile.nickname || '个人资料' }}</strong>
            <small v-if="profile.phone">{{ profile.phone.replace(/^(\d{3})\d{4}(\d{4})$/, '$1****$2') }}</small>
          </router-link>
          <router-link v-if="profile.id && !profile.phone" class="bind" to="/me/phone">绑定手机号 ›</router-link>
          <div class="badges">
            <span v-if="profile.can_show_real_name">✓ 已实名</span>
            <span v-if="auth.me">{{ auth.identitySummary.label }}</span>
          </div>
        </div>
        <router-link v-if="profile.id" class="preview" :to="'/users/' + profile.id + '/profile'">预览主页</router-link>
      </div>
      <MapleId v-if="profile.maple_id" :profile="profile" @saved="Object.assign(details,$event)" />
      <button class="bio" @click="bio = profile.signature || ''; editingBio = true">
        <span aria-hidden="true">{{ theme.current === 'terminal' ? '>' : profile.signature ? '❝' : '✎' }}</span>
        {{ profile.signature || (theme.current === 'terminal' ? '添加个性签名' : '写一句个性签名吧') }}
        <span v-if="theme.current === 'terminal'" aria-hidden="true">_</span>
      </button>
    </section>
    <AvatarCrop v-if="cropFile" :file="cropFile" @cancel="cropFile=null" @accept="useCrop" />
    <InfoSheet v-if="editingBio" title="个性签名" @dismiss="editingBio=false">
      <el-input v-model="bio" aria-label="个性签名" type="textarea" :rows="3" maxlength="100" show-word-limit :disabled="saving" />
      <button class="save-bio" :disabled="saving" @click="saveBio">保存签名</button>
    </InfoSheet>
    <button v-if="failed" class="retry" @click="load">资料加载失败，点击重试</button>
    <nav class="me-overview" aria-label="个人中心">
      <section v-for="group in groups" :key="group.title">
        <h2>{{ group.title }}</h2>
        <div class="me-list">
          <div v-if="group.house && auth.hasOwnerUnit" class="me-row">
            <PersonalIcon name="people" /><InviteButton />
          </div>
          <component v-for="row in group.rows" :key="row.label" class="me-row"
                     :is="row.to ? RouterLink : 'button'" :to="row.to" @click="row.to || (signatureOpen = true)">
            <PersonalIcon v-if="row.icon" :name="row.icon" />
            <UiIcon v-else name="clipboard" />
            <span>{{ row.label }}</span>
            <small v-if="row.note" :class="{ pending: row.pending, 'current-theme':row.icon === 'paint' }">{{ row.note }}</small>
          </component>
        </div>
      </section>
    </nav>
    <button type="button" class="me-logout" @click="logoutNow">退出登录</button>
    <el-dialog v-model="signatureOpen" title="手写签名" append-to-body destroy-on-close width="min(94vw,540px)" @closed="loadSignature">
      <SignatureManager />
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useHousingStore } from '@/stores/housing'
import { useThemeStore } from '@/theme/store'
import { useIsWide } from '@/layout/useBreakpoint'
import { approvalApi, meApi } from '@/shared/api'
import AuthImage from './parts/AuthImage.vue'
import InviteButton from './InviteButton.vue'
import SignatureManager from './SignatureManager.vue'
import PersonalIcon from './parts/PersonalIcon.vue'
import { ElMessage } from 'element-plus'
import { errorText } from '@/shared/format'
import { useAvatarEditor } from './me/useAvatarEditor'
import AvatarCrop from './me/AvatarCrop.vue'
import defaultAvatar from '../../../miniprogram/static/me/avatar.svg'
import InfoSheet from './parts/InfoSheet.vue'
import MapleId from './me/MapleId.vue'
import UiIcon from './UiIcon.vue'

const router = useRouter()
const auth = useAuthStore()
const housing = useHousingStore()
const theme = useThemeStore()
const isWide = useIsWide()
const images = import.meta.glob('../../../miniprogram/static/me/*.jpg', { eager:true, query:'?no-inline', import:'default' })
const art = file => images['../../../miniprogram/static/me/' + file]
const details = ref({})
const profile = computed(() => ({ ...auth.me?.profile, ...details.value }))
const { cropFile, avatarUploading, startCrop, useCrop, checkAvatar } = useAvatarEditor(url => { details.value.avatar_url = url })
const bio = ref('')
const editingBio = ref(false)
const saving = ref(false)
async function saveBio() {
  if (saving.value) return
  saving.value = true
  try {
    const updated = await meApi.updateProfile({ signature:bio.value })
    details.value.signature = updated?.signature ?? bio.value
    editingBio.value = false
    ElMessage.success('个性签名已保存')
  } catch (e) { ElMessage.error(errorText(e)) }
  finally { saving.value = false }
}
const failed = ref(false)
const signatureOpen = ref(false)
const signatureStatus = ref('')
const groups = computed(() => {
  const count = auth.me?.identities?.units?.length || 0
  const pending = auth.hasOwnerUnit && housing.pendingReviewCount
  return [
    { title:'我的家', house:true, rows:[
      { label:'我的房屋', icon:'home', to:'/units', note:count ? count + ' 套' : '' },
      { label:'身份认证', icon:'verify', to:'/units/pick?guide=1', note:count ? '已关联 ' + count + ' 套' : '去认证' },
      { label:'同住管理', icon:'people', pending, note:pending ? pending + ' 条待处理' : '',
        to:pending ? '/units/applications?tab=review' : count ? '/units/applications?tab=linked' : '/units/applications' }
    ] },
    { title:'账号与偏好', rows:[
      { label:'个人资料', icon:'user', to:'/me/profile' },
      { label:'账号安全', icon:'lock', to:'/me/settings?tab=security' },
      { label:'手写签名', note:signatureStatus.value },
      { label:'主题外观', icon:'paint', to:'/me/settings', note:theme.list.find(t => t.key === theme.current)?.name },
      { label:'隐私保护', icon:'lock', to:'/me/privacy' }
    ] }
  ]
})
async function loadSignature() {
  try { signatureStatus.value = (await approvalApi.signatureTemplate())?.version ? '已设置' : '未设置' }
  catch { signatureStatus.value = '查看' }
}
async function load() {
  failed.value = false
  try {
    await auth.ensureMe()
    details.value = await meApi.profile()
  } catch { failed.value = true }
}
onMounted(() => { load(); loadSignature() })
watch(isWide, wide => { if (wide) router.replace('/me/profile') })
async function logoutNow() {
  await auth.logout()
  housing.$reset()
  router.replace('/login')
}
</script>

<style scoped>
.phone-me { display:grid; gap:18px; grid-template-columns:minmax(0,1fr) }
.phone-me a { color:inherit; text-decoration:none }
.phone-me button { background:none; border:0; color:inherit; cursor:pointer; font:inherit }
.nameplate,.me-list,.phone-me .me-logout { overflow:hidden; background:var(--panel-bg); border:1px solid var(--panel-edge); border-radius:var(--panel-radius); box-shadow:var(--panel-shadow) }
.portrait { position:relative; isolation:isolate; display:flex; align-items:center; gap:10px; padding:16px 14px; min-height:clamp(112px,30vw,150px); box-sizing:border-box; background:var(--surface) }
.sky { position:absolute; inset:0; width:100%; height:100%; object-fit:fill; z-index:-1 }
.avatar { position:relative; border:3px solid var(--surface); border-radius:50%; background:var(--surface) }
.avatar img { display:block; border-radius:50% }
.camera { position:absolute; display:grid; place-items:center; bottom:-3px; right:-4px; width:22px; height:22px; background:var(--accent); color:var(--on-accent); border-radius:50%; border:2px solid var(--surface) }
.camera:empty::before { content:''; width:12px; height:9px; border:1.5px solid; border-radius:3px }
.camera:empty::after { content:''; position:absolute; width:4px; height:4px; border:1px solid; border-radius:50% }
.who { flex:1; min-width:0 }
.who strong { display:block; font-size:20px; line-height:1.35; white-space:nowrap; overflow:hidden; text-overflow:ellipsis }
.who small { display:block; margin:3px 0 7px; font-size:13px }
.badges { display:flex; gap:5px; flex-wrap:wrap }
.badges span,.phone-me .preview,.pending { font-size:12px; padding:3px 6px; border-radius:var(--radius-btn); background:var(--surface); color:var(--accent-text) }
.phone-me .preview { align-self:flex-start; flex:none; margin-top:-4px; padding:6px 8px }
.phone-me .bio { display:flex; align-items:center; gap:8px; width:calc(100% - 32px); margin:0 16px; padding:10px 0; min-height:44px; border-top:1px solid var(--line); font-size:14px; overflow-wrap:anywhere; text-align:left }
.phone-me .bio span,.phone-me .bind,.phone-me .retry,.phone-me .save-bio { color:var(--accent-text) }
.phone-me .bind,.phone-me .save-bio { display:flex; align-items:center; min-height:44px }
html[data-theme=terminal] .phone-me .bio { border-top-style:dashed }
html[data-theme=terminal] .me-overview h2::before { content:'// '; color:var(--accent) }
.me-overview { display:grid; gap:18px; min-width:0 }
.me-overview h2 { font-size:16px; margin:0 0 9px 4px }
.me-list { padding:0 15px }
.phone-me .me-row { display:flex; gap:12px; align-items:center; padding:0; min-height:54px; width:100%; font-size:15px; text-align:left }
.phone-me .me-row + .me-row { border-top:1px solid var(--line) }
.me-row .personal-icon,.me-row .ui-icon { width:25px; height:25px; color:var(--accent-text) }
.me-row span { flex:1 }
.me-row small { color:var(--muted); max-width:52%; overflow-wrap:anywhere; text-align:right }
.me-row small.pending { color:var(--accent-text); background:var(--tint); font-weight:600 }
.me-row::after { content:''; width:7px; height:7px; transform:rotate(45deg); border:solid var(--muted); border-width:1.5px 1.5px 0 0; margin-right:3px }
.me-row :deep(.invite-trigger) { flex:1; padding:0; height:50px; text-align:left; font:inherit; color:inherit }
.me-row:active { background:var(--tint) }
.phone-me .me-logout { min-height:48px; color:var(--danger); margin-bottom:12px }
</style>
