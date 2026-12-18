<template>
  <view>
    <view v-if="error" class="card" @click="reload">加载失败，点击重试</view>
    <view v-else-if="profile">
      <view class="card">
        <button class="entry" open-type="chooseAvatar" :disabled="busy" @chooseavatar="avatar">
          头像 <MyAvatar :src="profile.avatar_url" /> ›
        </button>
        <view class="entry" @click="edit('nickname')">昵称 <text>{{ profile.nickname || '未设置' }} ›</text></view>
        <picker class="profile-picker" :range="genders" :value="profile.gender || 0" @change="gender">
          <view class="entry">性别 <text>{{ genders[profile.gender] || '未设置' }} ›</text></view>
        </picker>
        <picker class="profile-picker" mode="date" :value="profile.birthday || today" :end="today" @change="birthday">
          <view class="entry">生日 <text>{{ profile.birthday || '未设置' }} ›</text></view>
        </picker>
        <view class="entry" @click="edit('signature')">个性签名 <text>{{ profile.signature || '未设置' }} ›</text></view>
      </view>
      <view v-if="editing" class="card">
        <view class="title">{{ editing === 'nickname' ? '昵称' : '个性签名' }}</view>
        <input v-if="editing === 'nickname'" v-model="draft" type="nickname" class="field" maxlength="30" placeholder="昵称" focus />
        <textarea v-else v-model="draft" class="field" maxlength="100" placeholder="个性签名（最多100字）" focus />
        <view class="row mt-16">
          <button class="btn btn--secondary" :disabled="busy" @click="editing = ''">取消</button>
          <button class="btn" :disabled="busy" @click="saveText">保存</button>
        </view>
      </view>
      <view class="card">
        <view class="title">账号与安全</view>
        <view class="entry" @click="go('phone')">绑定手机 <text>{{ masked }} ›</text></view>
        <view class="entry" @click="go('email')">邮箱验证 <text>{{ profile.email || '未绑定' }} ›</text></view>
        <view class="entry" @click="certify">实名信息 <text>{{ profile.real_name || (profile.can_show_real_name ? '已实名' : '去认证') }} ›</text></view>
      </view>
      <SignatureManager />
      <button class="card cancel" @click="go('cancel')">注销账号</button>
    </view>
    <view v-else class="card muted">正在加载资料…</view>
  </view>
</template>
<script setup>
import { ref, computed, onMounted } from 'vue'
import { api } from '@/utils/api'
import { useAuthStore } from '@/store/auth'
import { goHousing, maskPhone } from '@/utils/menu'
import MyAvatar from '@/components/MyAvatar.vue'
import SignatureManager from '@/components/SignatureManager.vue'
const auth = useAuthStore()
const genders = ['未设置','男','女']
const today = new Date(Date.now() + 8 * 3600000).toISOString().slice(0,10)
const profile = ref(null)
const masked = computed(() => maskPhone(profile.value?.phone))
const busy = ref(false)
const error = ref(false)
const editing = ref('')
const draft = ref('')
const go = path => uni.navigateTo({ url:'/pages/' + path + '/index' })
const certify = () => goHousing('auth')
let loading = false
async function reload() {
  if (loading || busy.value) return
  loading = true
  try { profile.value = await api.profile(); error.value = false }
  catch { error.value = true }
  finally { loading = false }
}
function edit(key) {
  if (busy.value) return
  draft.value = profile.value[key] || ''
  editing.value = key
}
function saveText() {
  if (editing.value === 'nickname' && !draft.value.trim()) return uni.showToast({ title:'请填写昵称', icon:'none' })
  save(editing.value, draft.value.trim())
}
const gender = e => save('gender', Number(e.detail.value))
const birthday = e => save('birthday', e.detail.value)
const avatar = e => { if (e.detail.avatarUrl) save('avatar_attachment_id', e.detail.avatarUrl) }
async function save(key, value) {
  if (busy.value) return
  busy.value = true
  try {
    if (key === 'avatar_attachment_id') value = (await api.upload(value, 'AVATAR')).id
    const data = await api.updateProfile({ [key]:value })
    profile.value = data?.id ? data : await api.profile()
    if (key === editing.value) editing.value = ''
    await auth.fetchMe().catch(() => null)
    uni.showToast({ title:'已保存', icon:'none' })
  } catch (e) { uni.showToast({ title:e.message, icon:'none' }) }
  finally { busy.value = false }
}
onMounted(reload)
defineExpose({ reload })
</script>
<style scoped>
.card .profile-picker { padding:0; margin:0; background:transparent; border:0; }
.entry { display:flex; justify-content:space-between; align-items:center; min-height:100rpx; font-size:30rpx; border-bottom:1px solid var(--line); }
.entry text { max-width:65%; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; color:var(--muted); font-size:27rpx; }
button.entry { padding:0 0 16rpx; background:transparent; color:var(--text); }
button.entry::after,.cancel::after { border:0; }
.cancel { color:var(--danger); font-size:30rpx; padding:10rpx; }
.field { width:100%; }
</style>
