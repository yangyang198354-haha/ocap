<template>
  <view class="profile-page" :class="theme.current">
    <view class="nameplate">
      <view class="profile-header">
        <image class="sky" :src="'/static/me/' + theme.current + '.jpg'" mode="scaleToFill" />
        <view class="avatar-anchor">
          <AvatarChooser portrait :disabled="avatarBusy" @select="uploadAvatar">
            <view class="portrait">
              <image class="avatar-image" mode="aspectFill" :src="avatar || '/static/me/avatar.svg'" />
              <view class="camera"><view class="camera-body" /></view>
            </view>
            <text v-if="uploading">正在上传头像</text>
          </AvatarChooser>
        </view>
        <view class="who edit-profile" role="button" hover-class="pressed" @click="edit('profile')">
          <view class="nickname">{{ profile.nickname || (loading ? '加载中…' : '未设置昵称') }}</view>
          <view v-if="profile.phone" class="phone">{{ phone }}</view>
          <view v-else-if="!loading" class="bind-phone" role="button" hover-class="pressed"
                aria-label="绑定手机号" @click.stop="navigatePortal('/pages/phone/index')">绑定手机号 ›</view>
          <view class="badges">
            <text v-if="profile.can_show_real_name" class="tag is-success">✓ 已实名</text>
            <text v-if="auth.me" class="badge tag">{{ auth.identitySummary.label }}</text>
          </view>
        </view>
        <view v-if="profile.id" class="public-profile" role="button" hover-class="pressed" @click="openProfile"><text class="preview-label">预览主页</text></view>
      </view>
      <MapleId :profile="profile" @saved="Object.assign(profile, $event)" />
      <view class="bio-row" :class="{ 'bio-empty': !bio }" role="button" hover-class="pressed"
            :aria-label="bio ? '编辑个性签名，' + bio : '添加个性签名'" @click="edit('signature')">
        <text v-if="terminal" class="bio-mark" aria-hidden="true">&gt;</text>
        <text v-else-if="bio" class="bio-mark quote" aria-hidden="true">❝</text>
        <view v-else class="glyph bio-pen" :style="icons.pen" aria-hidden="true" />
        <view class="bio-line">{{ bio || (terminal ? '添加个性签名' : '写一句个性签名吧') }}</view>
        <text v-if="terminal" class="bio-cursor" aria-hidden="true">_</text>
        <view v-if="!bio" class="chevron" aria-hidden="true" />
      </view>
    </view>
    <view class="heading">我的家</view>
    <view class="profile-group">
      <InviteEntry v-if="auth.ownerUnits?.length">
        <view class="profile-row invite-row">
          <image class="tile" :src="'/static/me/' + theme.current + '-people.svg'" />
          <text>邀请加入</text>
          <view class="chevron" />
        </view>
      </InviteEntry>
      <view v-for="item in housingRows" :key="item.key" class="profile-row shortcut" role="button" hover-class="pressed" @click="navigatePortal(item.url)">
        <image class="tile" :class="item.key" :src="item.src" />
        <text>{{ item.label }}</text>
        <text class="summary" :class="{ pending:item.alert }">{{ item.value }}</text>
        <view class="chevron" />
      </view>
    </view>
    <view class="heading">账号与偏好</view>
    <view class="profile-group">
      <view class="profile-row" role="button" hover-class="pressed" @click="edit('profile')">
        <image class="tile" :src="'/static/me/' + theme.current + '-user.svg'" />个人资料<view class="chevron" />
      </view>
      <view class="profile-row" role="button" hover-class="pressed" @click="navigatePortal('/pages/account/index?tab=security')">
        <view class="glyph" :style="icons.lock" />账号安全<view class="chevron" />
      </view>
      <view class="profile-row" role="button" hover-class="pressed" @click="navigatePortal('/pages/account/index?tab=signature')">
        <view class="glyph" :style="icons.pen" />手写签名<text class="summary">{{ signatureStatus }}</text><view class="chevron" />
      </view>
      <view class="profile-row" role="button" hover-class="pressed" @click="navigatePortal(STYLE_URL)">
        <image class="tile" :src="'/static/me/' + theme.current + '-paint.svg'" />主题外观<text class="summary current-style">{{ current.name }}</text><view class="chevron" />
      </view>
      <view class="profile-row" role="button" hover-class="pressed" @click="navigatePortal('/pages/privacy/index')">
        <image class="tile verification" :src="'/static/me/' + theme.current + '-lock.svg'" />{{ MP_USER_TITLES.privacy }}<view class="chevron" />
      </view>
    </view>
    <LogoutButton />

    <ProfileSheet v-if="active === 'profile'" title="编辑资料" confirm done-only :busy="saving" @close="close" @confirm="close">
      <view class="profile-group">
        <view v-for="field in fields" :key="field.key" class="profile-row" role="button"
              hover-class="pressed" @click="edit(field.key)">
          <text class="label">{{ field.label }}</text>
          <text class="summary">{{ field.value || '未填写' }}</text>
          <view class="chevron" />
        </view>
      </view>
      <view class="profile-group">
        <RealNameControl :profile="profile" :disabled="busy" @busy="saving = $event" @saved="updateProfile" />
      </view>
    </ProfileSheet>
    <BirthdayPicker v-else-if="active === 'birthday'" :value="profile.birthday" :busy="saving"
                    @close="close" @save="saveFields({ birthday: $event })" />
    <ProfileSheet v-else-if="active" :title="titles[active]" :busy="busy" @close="close">
      <view v-if="active === 'gender'">
        <view v-for="(name, index) in genders" :key="name" role="button"
              class="choice" :class="{ selected: index === profile.gender }"
              @click="saveFields({ gender: index })">{{ name }}{{ index === profile.gender ? '　✓' : '' }}</view>
      </view>
      <form v-else class="editor" @submit="submitText">
        <!-- 昵称由微信原生 form 收集，避免选择微信昵称时 input 事件晚于点击。 -->
        <button class="submit-text" form-type="submit" :disabled="busy">{{ busy ? '保存中' : '完成' }}</button>
        <input v-if="active === 'nickname'" v-model="draft" class="edit-box" name="nickname" type="nickname"
               maxlength="30" focus :disabled="busy" placeholder="使用微信昵称或手动输入" confirm-type="done"
               @blur="syncNickname" @confirm="submitText" />
        <textarea v-else v-model="draft" class="edit-box bio" maxlength="100" focus :disabled="busy" placeholder="写一句自我介绍" />
        <view class="counter">{{ draft.length }} / {{ active === 'nickname' ? 30 : 100 }}</view>
      </form>
    </ProfileSheet>
  </view>
</template>

<script setup>
import InviteEntry from '@/components/InviteEntry.vue'
import MapleId from '@/components/MapleId.vue'
import { computed, reactive, ref, watch } from 'vue'
import { api } from '@/utils/api'
import { getToken } from '@/utils/http'
import { avatarFile } from '@/utils/imageCache'
import LogoutButton from '@/components/LogoutButton.vue'
import { isOwner, maskPhone, MP_HOUSING_ENTRIES, MP_USER_TITLES, navigatePortal, STYLE_URL } from '@/utils/menu'
import { useAuthStore } from '@/store/auth'
import { useAccountTheme } from '@/utils/accountTheme'
import RealNameControl from '@/components/RealNameControl.vue'
import AvatarChooser from '@/components/AvatarChooser.vue'
import BirthdayPicker from './BirthdayPicker.vue'
import ProfileSheet from './ProfileSheet.vue'

const props = defineProps({ revision: Number, editRequested: Boolean })
const { theme, current, icons } = useAccountTheme()
const auth = useAuthStore()
const profile = reactive({ nickname: '', phone: '', email: '', gender: 0, birthday: '', signature: '' })
const terminal = computed(() => theme.current === 'terminal')
const bio = computed(() => profile.signature?.trim() || '')
const genders = ['未知', '男', '女']
const titles = { nickname: '昵称', gender: '性别', birthday: '生日', signature: '个性签名' }
const fields = computed(() => ['nickname', 'gender', 'birthday', 'signature'].map(key => ({
  key, label: titles[key], value: key === 'gender' ? genders[profile.gender || 0] : profile[key]
})))
const saving = ref(false)
const avatar = ref('')
const uploading = ref(false)
const loading = ref(true)
const busy = computed(() => loading.value || uploading.value || saving.value)
const avatarBusy = computed(() => uploading.value || saving.value || (loading.value && !profile.id))
const signatureStatus = ref('')
const housing = ref(null)
const phone = computed(() => maskPhone(profile.phone))
const housingRows = computed(() => {
  const units = housing.value?.units || auth.me?.identities?.units || []
  const owned = units.filter(isOwner)
  const pending = housing.value?.pending_review_count || 0
  const people = owned.reduce((total, u) => total + (u.residents?.length || 0), 0)
  const values = [
    units.length ? units.length + ' 套' : '去关联',
    owned.length ? '已关联 ' + owned.length + ' 套' : units.length ? '已关联' : '去关联房屋',
    pending ? pending + ' 条待处理' : !housing.value ? '查看' : owned.length ? people + ' 位同住人' : units.length ? '我的同住关系' : '申请加入'
  ]
  return MP_HOUSING_ENTRIES.map((item, i) => ({
    ...item, value:values[i], alert:i === 2 && pending > 0,
    src:'/static/me/' + theme.current + '-' + ['home','verify','people'][i] + '.svg'
  }))
})
const active = ref('')
const draft = ref('')
const textEdit = computed(() => ['nickname', 'signature'].includes(active.value))

let loadVersion = 0
async function load() {
  const version = ++loadVersion
  loading.value = true
  const previousId = profile.id
  const previousAvatar = profile.avatar_url
  try {
    await auth.fetchMe().catch(() => null)
    const data = await api.profile()
    if (version !== loadVersion) return
    Object.assign(profile, auth.me?.profile || {}, data)
  } catch (error) {
    if (version !== loadVersion) return
    Object.assign(profile, auth.me?.profile || {})
    uni.showToast({ title: error.message || '资料加载失败', icon: 'none' })
  }
  loading.value = false
  if (props.editRequested) active.value = 'profile'
  const source = profile.avatar_url
  if (profile.id !== previousId || source !== previousAvatar) avatar.value = ''
  if (source && uni.downloadFile && !avatar.value) {
    const token = getToken()
    avatarFile(source).then(file => {
      if (getToken() === token && !avatar.value && source === profile.avatar_url) avatar.value = file
    })
  }
}

let returnTo = ''
function edit(key) {
  if (busy.value) return
  returnTo = active.value
  draft.value = key === 'nickname' || key === 'signature' ? profile[key] || '' : ''
  active.value = key
}
function close() {
  active.value = returnTo
  returnTo = ''
}
function syncNickname(event) {
  if (active.value === 'nickname' && typeof event.detail?.value === 'string') draft.value = event.detail.value
}
function submitText(event) {
  if (!textEdit.value) return
  syncNickname(event)
  const nickname = (event.detail?.value?.nickname ?? draft.value).trim()
  if (active.value === 'nickname' && !nickname) {
    uni.showToast({ title: '请输入昵称', icon: 'none' })
    return
  }
  return saveFields(active.value === 'nickname' ? { nickname } : { signature: draft.value })
}

async function saveFields(fields) {
  if (busy.value) return
  saving.value = true
  try {
    Object.assign(profile, fields, await api.updateProfile(fields))
    close()
    await auth.fetchMe().catch(() => null)
    uni.showToast({ title: '已保存', icon: 'none' })
  } catch (e) {
    uni.showToast({ title: e.message, icon: 'none' })
  } finally {
    saving.value = false
  }
}

function updateProfile(data) {
  Object.assign(profile, data)
}

async function uploadAvatar(url) {
  if (!url || avatarBusy.value) return
  // 从原生相册或相机返回时 onShow 可能先于 chooseavatar，忽略这次刷新中的旧头像。
  if (loading.value) {
    loadVersion++
    loading.value = false
  }
  uploading.value = true
  try {
    const file = await api.upload(url, 'AVATAR')
    Object.assign(profile, await api.updateProfile({ avatar_attachment_id: file.id }))
    avatar.value = url
    await auth.fetchMe().catch(() => null)
    uni.showToast({ title: '头像已更新', icon: 'none' })
  } catch (error) {
    uni.showToast({ title: error.message, icon: 'none' })
  } finally {
    uploading.value = false
  }
}

function openProfile() {
  navigatePortal('/pages/account/user?id=' + profile.id)
}

watch(() => props.revision, () => {
  // 从微信原生界面返回时保留未提交的编辑状态。
  if (active.value || uploading.value || saving.value) return
  load()
  const revision = props.revision
  api.housing().catch(() => null).then(data => {
    if (revision === props.revision) housing.value = data
  })
  api.signatureTemplate().then(data => { signatureStatus.value = data?.version ? '已设置' : '未设置' })
    .catch(() => { signatureStatus.value = '查看' })
}, { immediate: true })
</script>

<style scoped>
.avatar-anchor { position: relative; z-index: 1; text-align: center; font-size: 26rpx; color: var(--accent-text); font-weight: 600; }
.portrait { position: relative; width: 112rpx; height: 112rpx; margin: 0 auto; line-height: 112rpx; border-radius: 50%; background: var(--overlay); border: 6rpx solid var(--overlay); box-shadow: var(--shadow); font-size: 64rpx; }
.avatar-image { display: block; width: 100%; height: 100%; border-radius: 50%; }
.camera { position: absolute; bottom: -4rpx; right: -8rpx; display: flex; align-items: center; justify-content: center; width: 42rpx; height: 42rpx; border-radius: 50%; background: var(--accent-text); border: 4rpx solid var(--overlay); color: var(--on-accent); }
.camera-body { width: 25rpx; height: 18rpx; border: 3rpx solid currentColor; border-radius: 5rpx; position: relative; }
.camera-body::before { content: ""; position: absolute; width: 10rpx; height: 4rpx; left: 7rpx; top: -7rpx; background: currentColor; }
.camera-body::after { content: ""; display: block; width: 8rpx; height: 8rpx; border: 2rpx solid currentColor; margin: 3rpx auto; border-radius: 50%; }
.profile-group { margin: 0 var(--ui-gutter) var(--ui-gap); padding: 0 var(--ui-inset); background: var(--profile-card,var(--surface)); border: 1px solid var(--line); border-radius: var(--profile-radius,var(--radius-lg)); }
.profile-row { min-height: 54px; display: flex; align-items: center; font-size: var(--ui-body); color: var(--text); }
.profile-row + .profile-row, .choice + .choice { border-top: 1px solid var(--line); }
.invite-row { border-bottom: 1px solid var(--line); }
.pressed { opacity: .55; }
.label { flex: none; }
.summary { font-family: var(--profile-value-font,inherit); margin-left: auto; padding-left: 24rpx; font-size: 28rpx; color: var(--muted); white-space: nowrap; text-overflow: ellipsis; overflow: hidden; min-width: 0; }
.chevron { width: 12rpx; height: 12rpx; margin-left: auto; margin-right: 6rpx; border-top: 3rpx solid var(--muted); border-right: 3rpx solid var(--muted); transform: rotate(45deg); opacity: .7; flex: none; }
.summary + .chevron { margin-left: 20rpx; }
.glyph { width: 36rpx; height: 36rpx; margin-right: 20rpx; flex: none; background-size: contain; }
.note, .counter { font-size: 24rpx; color: var(--muted); }
.choice { text-align: center; font-size: 32rpx; line-height: 108rpx; }
.selected { font-weight: 600; color: var(--accent-text); }
.editor { display: block; position: relative; padding: 36rpx; }
.editor .submit-text { position: absolute; top: -100rpx; right: 0; width: 132rpx; height: 100rpx; padding: 0; color: var(--accent-text); font-size: 30rpx; font-weight: 600; border: none; background: transparent; }
.submit-text::after { border: none; }
.edit-box { box-sizing: border-box; background: var(--bg); color: var(--text); width: 100%; height: 100rpx; border-radius: var(--radius-md); padding: 20rpx 24rpx; font-size: 30rpx; }
.bio { height: 240rpx; }
.counter { margin-top: 14rpx; text-align: right; }
.profile-header { display:flex; align-items:center; gap:var(--ui-gap); background:var(--profile-sky,var(--hero)); position:relative; isolation:isolate; padding:var(--ui-inset); min-height:226rpx; box-sizing:border-box; }
.sky { position:absolute; inset:0; width:100%; height:100%; z-index:-1; }
.who { min-width:0; flex:1; position:relative; }
.nickname { max-width:270rpx; font-size:40rpx; font-weight:700; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.phone { font-size:27rpx; margin:6rpx 0 14rpx; }
.bind-phone { display:flex; align-items:center; min-height:var(--ui-target); width:fit-content; color:var(--accent-text); font-size:14px; font-weight:600; }
.badges { display:flex; align-items:center; gap:6px; flex-wrap:wrap; }
.badges .tag { display:inline-flex; align-items:center; padding:0 6px; min-height:22px; font-size:12px; line-height:1.4; background:var(--surface); color:var(--accent-text); }
.badges .tag.is-success { background:var(--success-bg); color:var(--success); }
.heading { margin:32rpx 34rpx 16rpx; font-size:30rpx; font-weight:650; }
.terminal .heading::before { content:"// "; color:var(--accent); }
.profile-page { padding:20rpx 0 40rpx; }
.nameplate {
  margin:0 var(--ui-gutter); border-radius:var(--profile-radius,var(--radius-lg));
  border:1px solid var(--line); overflow:hidden; background:var(--surface);
}
.public-profile {
  align-self:flex-start; flex:none; margin-top:-8px; min-height:var(--ui-target);
  display:flex; align-items:center; font-size:12px; color:var(--accent-text);
}
.preview-label { padding:4px 7px; border-radius:var(--ui-control); background:var(--surface); }
.bio-row {
  display:flex; align-items:center; min-height:var(--ui-target); box-sizing:border-box;
  margin:0 var(--ui-inset); padding:10px 0; border-top:1px solid var(--line);
  font-size:14px; line-height:21px; color:var(--text);
}
.bio-empty { color:var(--muted); font-size:13px }
.bio-line {
  min-width:0; display:-webkit-box; -webkit-box-orient:vertical; -webkit-line-clamp:2;
  max-height:42px; overflow:hidden; text-overflow:ellipsis; word-break:break-all;
}
.bio-mark { flex:none; margin-right:8px; color:var(--accent); font-weight:700; }
.bio-mark.quote { font-size:20px; opacity:.75; }
.bio-pen { width:16px; height:16px; margin-right:8px; }
.neon .bio-row { border-color:var(--cyber-glow); }
.terminal .bio-row { border-top-style:dashed; border-color:var(--border-strong); }
.bio-cursor { flex:none; align-self:flex-end; color:var(--accent); font-family:var(--mono); }
.tile, .profile-row .glyph { box-sizing:content-box; width:40rpx; height:40rpx; padding:10rpx; margin-right:20rpx; flex:none; border-radius:var(--radius-sm); background-color:var(--glass); background-repeat:no-repeat; background-size:40rpx 40rpx; background-position:center; }
.verification { background-color:var(--success-bg); }
.residents,.summary.pending { background-color:var(--warning-bg); }
.summary.pending { color:var(--warning); border-radius:var(--radius-md); padding:4rpx 12rpx; }
.terminal .nameplate { border-color:var(--accent); }
.terminal .tile { background:transparent; }
.neon .profile-group { box-shadow:var(--inset-highlight); }
</style>
