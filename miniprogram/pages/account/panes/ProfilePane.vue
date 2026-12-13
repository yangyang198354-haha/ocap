<!-- MOD-182：个人资料面板（昵称编辑 + 手机号/邮箱只读摘要；供“个人资料”页 Tab 使用） -->
<template>
  <view>
    <view class="card">
      <view class="title">个人资料</view>
      <input v-model="profile.nickname" type="nickname" placeholder="昵称" class="field" />
      <view class="row mt-16">
        <picker :range="genders" :value="profile.gender || 0" @change="profile.gender = Number($event.detail.value)">
          <view class="field">{{ genders[profile.gender || 0] }}</view>
        </picker>
        <picker mode="date" :value="profile.birthday || ''" @change="profile.birthday = $event.detail.value">
          <view class="field">{{ profile.birthday || '生日（选填）' }}</view>
        </picker>
        <button v-if="profile.birthday" class="btn btn--compact btn--secondary" @click="profile.birthday = ''">清空</button>
      </view>
      <button class="btn mt-16" :disabled="saving" @click="save">保存</button>
      <view class="muted mt-16">手机号：{{ profile.phone || '未绑定' }}；邮箱：{{ profile.email || '未填写' }}</view>
      <button class="btn btn--secondary mt-16" open-type="chooseAvatar" :disabled="uploading" @chooseavatar="uploadAvatar">
        {{ uploading ? '处理并上传中' : '更换头像' }}
      </button>
      <image v-if="avatar" :src="avatar" class="avatar" mode="aspectFill" />
    </view>
    <view class="card">
      <view class="title">签名档</view>
      <textarea v-model="profile.signature" class="field signature" maxlength="100" placeholder="写一句自我介绍（不超过 100 字）" />
      <view class="row mt-16">
        <button class="btn btn--compact" :disabled="saving" @click="saveFields({ signature: profile.signature || '' })">保存签名档</button>
        <button v-if="auth.me?.profile?.id" class="btn btn--compact btn--secondary" @click="openProfile">查看我的主页</button>
      </view>
    </view>
    <view class="card">
      <view class="title">实名展示</view>
      <view v-if="profile.can_show_real_name" class="row">
        <switch :checked="profile.real_name_visible" :disabled="saving" @change="toggleRealName($event.detail.value)" />
        <text>{{ profile.real_name_visible ? '主页将展示实名：' + (profile.real_name || '（未取到清册姓名）') : '主页仅展示昵称' }}</text>
      </view>
      <view v-else class="muted">仅已验证产权业主可设置</view>
    </view>
    <SignatureManager />
  </view>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { api } from '@/utils/api'
import { useAuthStore } from '@/store/auth'
import SignatureManager from '@/components/SignatureManager.vue'

const auth = useAuthStore()
const profile = reactive({ nickname: '', phone: '', email: '', gender: 0, birthday: '', signature: '' })
const genders = ['未知', '男', '女']
const saving = ref(false)
const avatar = ref('')
const uploading = ref(false)

async function load() {
  try {
    await auth.fetchMe().catch(() => null)
    Object.assign(profile, auth.me?.profile || {}, await api.profile())
  } catch (e) {
    Object.assign(profile, auth.me?.profile || {})
  }
}

function save() {
  return saveFields({ nickname: profile.nickname, gender: profile.gender, birthday: profile.birthday || null })
}

async function saveFields(fields) {
  if (saving.value) return
  saving.value = true
  try {
    Object.assign(profile, await api.updateProfile(fields))
    await auth.fetchMe().catch(() => null)
    uni.showToast({ title: '已保存', icon: 'none' })
  } catch (e) {
    uni.showToast({ title: e.message, icon: 'none' })
  } finally {
    saving.value = false
  }
}

function toggleRealName(value) {
  return saveFields({ real_name_visible: Boolean(value) })
}

async function uploadAvatar(event) {
  const url = event.detail.avatarUrl
  if (!url || uploading.value) return
  uploading.value = true
  try {
    const file = await api.upload(url, 'AVATAR')
    await api.updateProfile({ avatar_attachment_id: file.id })
    avatar.value = url
    await auth.fetchMe().catch(() => null)
  } catch (error) {
    uni.showToast({ title: error.message, icon: 'none' })
  } finally {
    uploading.value = false
  }
}

function openProfile() {
  uni.navigateTo({ url: '/pages/account/user?id=' + auth.me.profile.id })
}

onMounted(load)
</script>

<style scoped>
.avatar { width: 64px; height: 64px; border-radius: 50%; display: block; margin-top: 8px; }
.signature { width: 100%; min-height: 72px; height: auto; }
</style>
