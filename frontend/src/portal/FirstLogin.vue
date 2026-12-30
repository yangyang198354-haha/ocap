<template>
  <main class="first-login">
    <img class="sky" :src="skies['../../../miniprogram/static/profile/'+theme.current+'.jpg']" alt="">
    <section v-if="stage==='register'" class="card stage">
      <h1>注册成功</h1>
      <p>已为你生成红枫号，可在「我的」中查看或修改。</p>
      <MapleId v-if="profile.maple_id" :profile="profile" @saved="Object.assign(profile,$event)" />
      <p>设置密码后，可使用手机号或红枫号登录。也可以稍后在「账号安全」中设置。</p>
      <MePassword v-if="setting" first @busy="busy=$event" @saved="finish" />
      <el-button v-else type="primary" @click="setting=true">设置登录密码</el-button>
      <el-button :disabled="busy" @click="finish">暂不设置，直接进入</el-button>
      <el-button v-if="!setting" link @click="stage='profile'">完善个人资料 ›</el-button>
    </section>
    <section v-else-if="stage==='profile'" class="card stage">
      <el-upload :show-file-list="false" :http-request="startCrop" :before-upload="checkAvatar" :disabled="busy" accept=".jpg,.jpeg,.png">
        <div class="portrait">
          <img v-if="preview || !profile.avatar_url" :src="preview || leaves['../../../miniprogram/static/login/'+theme.current+'-maple.png']" alt="">
          <AuthImage v-else :src="profile.avatar_url" :size="88" alt="当前头像" />
          <span>{{ preview || profile.avatar_url?'更换头像':'选择头像' }}</span>
        </div>
      </el-upload>
      <h1>欢迎加入赛博红枫</h1>
      <p>设置一张社区名片，让邻居认识你。</p>
      <form @submit.prevent="save">
        <label for="community-name">社区昵称</label>
        <el-input id="community-name" v-model="nickname" autocomplete="nickname" maxlength="30" show-word-limit :disabled="busy" placeholder="输入昵称" />
        <small>头像和昵称均为选填，可在「我的」中修改。</small>
        <p v-if="issue" role="alert">{{ issue }}</p>
        <el-button native-type="submit" type="primary" :disabled="!nickname.trim() && !avatar" :loading="busy">保存并继续</el-button>
      </form>
      <el-button :disabled="busy" @click="advance">稍后设置</el-button>
    </section>
    <GuidedPhone v-if="phoneStarted" v-show="stage==='phone' || stage==='done'" :destination="destination" :label="nextLabel" @back="stage='profile'" @done="stage='done'" @finish="finish" />
    <small v-if="stage==='register'" class="next">下一步 · {{ nextLabel }}</small>
    <div v-if="guide" class="steps" aria-label="设置进度">
      <i v-for="name in ['profile','phone','done']" :key="name" :aria-current="stage===name?'step':undefined" />
    </div>
    <AvatarCrop v-if="cropFile" staged :file="cropFile" @cancel="cropFile=null" @accept="selectAvatar" />
  </main>
</template>
<script setup>
import { computed, onMounted, onUnmounted, provide, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useThemeStore } from '@/theme/store'
import { useAuthStore } from '@/stores/auth'
import { meApi, attachmentApi } from '@/shared/api'
import { errorText } from '@/shared/format'
import MapleId from './me/MapleId.vue'
import MePassword from './me/MePassword.vue'
import GuidedPhone from './me/GuidedPhone.vue'
import AvatarCrop from './me/AvatarCrop.vue'
import AuthImage from './parts/AuthImage.vue'
import { useAvatarEditor } from './me/useAvatarEditor'

provide('mobileAccount',ref(true))
const router=useRouter(), auth=useAuthStore(), theme=useThemeStore()
const skies=import.meta.glob('../../../miniprogram/static/profile/*.jpg',{eager:true,query:'?no-inline',import:'default'})
const leaves=import.meta.glob('../../../miniprogram/static/login/*-maple.png',{eager:true,import:'default'})
const {source,next}=window.history.state || {}
const stage=ref(source==='register'?'register':'profile')
const destination=ref(typeof next==='string' && /^\/(?![\/\\])/.test(next) && !next.startsWith('/profile-setup') ? next : '/')
const nextLabel=computed(()=>destination.value.startsWith('/join#')?'返回邀请':destination.value==='/units/pick'?'确认房屋':destination.value==='/'?'进入首页':'返回原页面')
const profile=ref({...auth.me?.profile, maple_id:auth.me?.profile?.maple_id || auth.me?.maple_id})
const phoneStarted=ref(false)
const guide=computed(()=>source==='wechat' && !profile.value.phone)
const nickname=ref(profile.value.nickname || '')
const busy=ref(false), setting=ref(false), issue=ref('')
const {cropFile,startCrop,checkAvatar}=useAvatarEditor()
const preview=ref(''), avatar=ref(null)
let uploaded=null
function selectAvatar(file) {
  cropFile.value=null
  uploaded=null
  if (preview.value) URL.revokeObjectURL(preview.value)
  preview.value=URL.createObjectURL(file)
  avatar.value=file
}
onUnmounted(()=>{ if (preview.value) URL.revokeObjectURL(preview.value) })
onMounted(async()=>{
  if (!auth.me?.profile || !profile.value.maple_id) {
    const data=await meApi.profile().catch(()=>null)
    if (data) Object.assign(profile.value,data)
  }
})
function finish() { router.replace(destination.value) }
function advance() {
  if (guide.value) { phoneStarted.value=true; stage.value='phone' }
  else finish()
}
async function save() {
  const name=nickname.value.trim()
  if (busy.value || (!name && !avatar.value)) return
  issue.value=''
  busy.value=true
  try {
    if (avatar.value && !uploaded) uploaded=await attachmentApi.upload(avatar.value,'AVATAR')
    const data=await meApi.updateProfile({
      ...(name?{nickname:name}:{}),
      ...(uploaded?{avatar_attachment_id:uploaded.id}:{})
    })
    Object.assign(profile.value,data)
    await auth.fetchMe().catch(()=>null)
    advance()
  } catch(e) { issue.value=errorText(e) }
  finally { busy.value=false }
}
</script>
<style scoped>
.first-login { box-sizing:border-box; min-height:100dvh; display:flex; flex-direction:column; justify-content:center; align-items:center; isolation:isolate; gap:18px; padding:calc(30px + env(safe-area-inset-top)) 16px calc(38px + env(safe-area-inset-bottom)) }
.sky { position:fixed; inset:0; width:100%; height:100%; object-fit:cover; z-index:-1 }
.stage { box-sizing:border-box; width:min(100%,440px); padding:24px 18px; text-align:center; overflow-wrap:anywhere }
.stage,.stage form { display:grid; grid-template-columns:minmax(0,1fr); gap:14px }
.stage :deep(h1) { font-size:22px; margin:0 }
.stage :deep(p),.stage small,.next { margin:0; color:var(--muted); line-height:1.6 }
.stage label,.stage small { text-align:left }
.stage :deep(.el-input__wrapper),.stage :deep(.el-button) { min-height:46px; margin-left:0; width:100% }
.stage :deep(.el-input__inner) { font-size:16px }
.stage :deep(.card),.stage :deep(.page) { padding:0; border:0; margin:0; background:none; box-shadow:none }
.stage :deep(.row) { display:grid; gap:10px; grid-template-columns:minmax(0,1fr) }
.stage :deep(.el-input) { max-width:none !important }
.portrait { display:grid; gap:8px; justify-items:center; color:var(--accent-text) }
.portrait img { width:88px; height:88px; border-radius:50%; object-fit:contain; background:var(--surface) }
.stage :deep([role=alert]) { color:var(--danger) }
.steps,.next { display:flex; gap:8px; padding:8px 14px; border-radius:var(--radius-btn); background:var(--surface) }
.steps i { width:8px; height:8px; background:var(--line); border-radius:8px }
.steps i[aria-current] { width:24px; background:var(--accent) }
</style>
