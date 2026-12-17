<template>
  <view class="profile-page">
    <view class="profile-hero">
      <view class="gear" role="button" aria-label="设置" hover-class="pressed" @click="navigatePortal('/pages/settings/index')">
        <view class="glyph" :style="icons.gear" />
      </view>
      <view class="sun" />
      <view class="skyline" aria-hidden="true">
        <view v-for="(height, index) in buildings" :key="index" class="building" :style="{height: height + '%'}" />
      </view>
      <view class="avatar-anchor">
        <AvatarChooser :disabled="avatarBusy" @select="uploadAvatar">
          <view class="portrait">
            <image v-if="avatar" :src="avatar" class="avatar-image" mode="aspectFill" />
            <text v-else>{{ initial }}</text>
            <view class="camera"><view class="camera-body" /></view>
          </view>
          <text v-if="uploading">正在上传头像</text>
        </AvatarChooser>
      </view>
    </view>
    <view class="identity">
      <view class="person">
        <text class="nickname">{{ profile.nickname || (loading ? '加载中…' : '未设置昵称') }}</text>
        <view v-if="auth.me" class="badge">
          <view v-if="auth.hasOwnerUnit" class="glyph" :style="icons.shield" />
          {{ auth.identitySummary.label }}
        </view>
      </view>
      <view class="bio-line">{{ profile.signature || '还没有填写个性签名' }}</view>
      <view class="actions">
        <view class="action edit-profile" role="button" hover-class="pressed" @click="edit('profile')">
          <view class="glyph" :style="icons.edit" />编辑资料
        </view>
        <view v-if="profile.id" class="action public-profile" role="button" hover-class="pressed" @click="openProfile">
          <view class="glyph" :style="icons.user" />预览主页
        </view>
      </view>
    </view>
    <view class="profile-group housing">
      <view class="heading">
        <text>我的房屋</text>
        <text v-if="auth.hasOwnerUnit" class="note">已认证 {{ auth.ownerUnits.length }} 套</text>
        <text v-else-if="auth.me?.identities?.units?.length" class="note">已关联 {{ auth.me.identities.units.length }} 套</text>
        <text v-else-if="auth.me" class="verify-link" role="button" @click="navigatePortal('/pages/units/index')">去认证 ›</text>
      </view>
      <view class="shortcuts">
        <view v-for="item in MP_HOUSING_ENTRIES" :key="item.key" class="shortcut" role="button"
              hover-class="pressed" @click="navigatePortal(item.url)">
          <view class="tile" :class="item.key"><view class="glyph" :style="icons[item.key]" /></view>
          <text>{{ item.label }}</text>
        </view>
      </view>
    </view>
    <view class="profile-group">
      <view class="profile-row" role="button" hover-class="pressed" @click="navigatePortal('/pages/account/index?tab=signature')">
        <view class="glyph" :style="icons.pen" />审批手写签字<text class="summary">{{ signatureStatus }}</text><view class="chevron" />
      </view>
      <view class="profile-row" role="button" hover-class="pressed" @click="navigatePortal(STYLE_URL)">
        <view class="glyph" :style="icons.colors" />界面风格<text class="summary current-style">{{ current.name }}</text><view class="chevron" />
      </view>
    </view>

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
import { computed, reactive, ref, watch } from 'vue'
import { api } from '@/utils/api'
import { getToken, mediaUrl } from '@/utils/http'
import { MP_HOUSING_ENTRIES, navigatePortal, STYLE_URL } from '@/utils/menu'
import { useAuthStore } from '@/store/auth'
import { useAccountTheme } from '@/utils/accountTheme'
import RealNameControl from '@/components/RealNameControl.vue'
import AvatarChooser from '@/components/AvatarChooser.vue'
import BirthdayPicker from './BirthdayPicker.vue'
import ProfileSheet from './ProfileSheet.vue'

const props = defineProps({ revision: Number, editRequested: Boolean })
const { current, icons } = useAccountTheme()
const auth = useAuthStore()
const profile = reactive({ nickname: '', phone: '', email: '', gender: 0, birthday: '', signature: '' })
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
const initial = computed(() => Array.from(profile.nickname || '我')[0])
const active = ref('')
const draft = ref('')
const textEdit = computed(() => ['nickname', 'signature'].includes(active.value))
const buildings = [58, 76, 48, 85, 59, 38, 43, 32, 40, 29, 36, 44, 52, 71, 56, 80, 64, 48]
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
    uni.downloadFile({
      url: mediaUrl(source),
      header: /^https?:\/\//i.test(source) ? {} : { Authorization: 'Bearer ' + getToken() },
      success: ({ statusCode, tempFilePath }) => {
        if (statusCode === 200 && !avatar.value && source === profile.avatar_url) avatar.value = tempFilePath
      }
    })
  }
}

function edit(key) {
  if (busy.value) return
  draft.value = key === 'nickname' || key === 'signature' ? profile[key] || '' : ''
  active.value = key
}
function close() {
  active.value = active.value === 'profile' ? '' : 'profile'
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
    active.value = 'profile'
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
  uni.navigateTo({ url: '/pages/account/user?id=' + profile.id })
}

watch(() => props.revision, () => {
  // 从微信原生界面返回时保留未提交的编辑状态。
  if (active.value || uploading.value || saving.value) return
  load()
  api.signatureTemplate().then(data => { signatureStatus.value = data?.version ? '已设置' : '未设置' })
    .catch(() => { signatureStatus.value = '查看' })
}, { immediate: true })
</script>

<style scoped>
.profile-page { padding-bottom: 4rpx; }
.profile-hero { position: relative; display: flex; justify-content: center; align-items: center; height: 254rpx; background: var(--profile-sky,var(--hero)); }
.sun { position: absolute; right: 16%; top: 12%; width: 72rpx; height: 72rpx; border-radius: 50%; background: var(--profile-sun,var(--accent-2)); opacity: .9; }
.skyline { position: absolute; inset: 36rpx 0 0; display: flex; align-items: flex-end; overflow: hidden; }
.building { flex: 1; margin: 0 2rpx; background: var(--profile-city,var(--accent)); opacity: .25; position: relative; }
.building::before { content: ""; position: absolute; top: -10rpx; left: 20%; width: 60%; height: 10rpx; background: inherit; }
.building::after { content: ""; position: absolute; inset: 10rpx 4rpx; background: radial-gradient(ellipse at center,var(--bg) 32%,transparent 34%) 0 0 / 10rpx 16rpx; }
.profile-hero::after { content: ""; position: absolute; inset: 46% 0 0; background: linear-gradient(transparent,var(--bg)); }
.avatar-anchor { position: relative; z-index: 1; text-align: center; font-size: 26rpx; color: var(--accent-text); font-weight: 600; }
.portrait { position: relative; width: 170rpx; height: 170rpx; margin: 0 auto; line-height: 170rpx; border-radius: 50%; background: var(--overlay); border: 6rpx solid var(--overlay); box-shadow: var(--shadow); font-size: 64rpx; }
.avatar-image { display: block; width: 100%; height: 100%; border-radius: 50%; }
.camera { position: absolute; bottom: -4rpx; right: -8rpx; display: flex; align-items: center; justify-content: center; width: 50rpx; height: 50rpx; border-radius: 50%; background: var(--accent-text); border: 4rpx solid var(--overlay); color: var(--on-accent); }
.camera-body { width: 25rpx; height: 18rpx; border: 3rpx solid currentColor; border-radius: 5rpx; position: relative; }
.camera-body::before { content: ""; position: absolute; width: 10rpx; height: 4rpx; left: 7rpx; top: -7rpx; background: currentColor; }
.camera-body::after { content: ""; display: block; width: 8rpx; height: 8rpx; border: 2rpx solid currentColor; margin: 3rpx auto; border-radius: 50%; }
.profile-group { margin: 0 28rpx 26rpx; padding: 0 30rpx; background: var(--profile-card,var(--surface)); border: 1px solid var(--line); border-radius: var(--profile-radius,var(--radius-lg)); }
.profile-row { min-height: 108rpx; display: flex; align-items: center; font-size: 30rpx; color: var(--text); }
.profile-row + .profile-row, .choice + .choice { border-top: 1px solid var(--line); }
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
.gear { position: absolute; top: 6rpx; right: 14rpx; width: 88rpx; height: 88rpx; z-index: 2; display: flex; align-items: center; justify-content: center; }
.gear .glyph { width: 44rpx; height: 44rpx; margin: 0; }
.identity { text-align: center; margin: 0 36rpx 40rpx; }
.person, .badge, .actions, .action, .heading, .shortcuts, .shortcut, .tile { display: flex; align-items: center; justify-content: center; }
.nickname, .bio-line { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.nickname { font-size: 44rpx; font-weight: 700; min-width: 0; }
.badge { flex: none; margin-left: 16rpx; font-size: 22rpx; color: var(--accent-text); font-weight: 600; border-radius: var(--profile-action-radius,var(--radius-btn)); padding: 5rpx 16rpx; background: var(--profile-badge,var(--glass)); }
.badge .glyph { width: 26rpx; height: 26rpx; margin-right: 6rpx; }
.bio-line { color: var(--muted); font-size: 26rpx; margin: 6rpx auto 26rpx; }
.actions { gap: 24rpx; }
.action { height: 80rpx; padding: 0 38rpx; border-radius: var(--profile-action-radius,var(--radius-btn)); font-size: 28rpx; background: var(--surface); border: 1px solid var(--line); }
.action .glyph { width: 32rpx; height: 32rpx; margin-right: 12rpx; }
.edit-profile { background: var(--profile-action,var(--accent-bg)); color: var(--profile-action-text,var(--on-accent)); font-weight: 600; border-color: transparent; }
.edit-profile .glyph { filter: var(--profile-edit-icon,none); }
.profile-group.housing { padding: 28rpx 20rpx 30rpx; }
.heading { justify-content: space-between; padding: 0 10rpx 26rpx; font-size: 32rpx; font-weight: 600; }
.heading .note { font-weight: 400; }
.verify-link { font-size: 26rpx; color: var(--accent-text); }
.shortcut { flex: 1; flex-direction: column; gap: 12rpx; font-size: 26rpx; }
.tile { width: 90rpx; height: 90rpx; border-radius: var(--radius-md); background: var(--profile-badge,var(--glass)); }
.tile.verification { background: var(--success-bg); }
.tile.residents { background: var(--warning-bg); }
.tile .glyph { width: 50rpx; height: 50rpx; margin: 0; }
</style>
