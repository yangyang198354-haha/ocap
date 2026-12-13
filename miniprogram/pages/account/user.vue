<template>
  <ThemeRoot>
    <view class="page-head"><view class="page-title">用户主页</view></view>
    <view class="card">
      <view v-if="loading" class="muted">加载中…</view>
      <template v-else-if="profile">
        <view class="row">
          <image v-if="avatar" :src="avatar" mode="aspectFill" class="avatar" />
          <view>
            <view class="title">{{ profile.nickname || '未设置昵称' }}</view>
            <view v-if="profile.real_name" class="real-name row">
              <text>实名：{{ profile.real_name }}</text>
              <text class="tag is-success">✓ 已实名认证</text>
            </view>
            <text class="tag">{{ profile.identity?.label || '游客' }}</text>
          </view>
        </view>
        <button v-if="profile.is_self" class="btn btn--compact btn--secondary mt-16" @click="navigatePortal('/pages/account/index')">编辑资料</button>
        <view class="list-item mt-16"><view class="muted">签名档</view><view>{{ profile.signature || '这个人很懒，什么都没写' }}</view></view>
      </template>
      <view v-else class="muted">用户不存在或已注销</view>
    </view>
  </ThemeRoot>
</template>

<script setup>
import { ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import ThemeRoot from '@/components/ThemeRoot.vue'
import { api } from '@/utils/api'
import { mediaUrl, getToken } from '@/utils/http'
import { navigatePortal } from '@/utils/menu'

const profile = ref(null)
const avatar = ref('')
const loading = ref(true)

onLoad(async (query) => {
  try {
    if (!query?.id) return
    profile.value = await api.userProfile(query.id)
    const source = profile.value?.avatar_url
    if (source && uni.downloadFile) {
      uni.downloadFile({
        url: mediaUrl(source),
        header: /^https?:\/\//i.test(source) ? {} : { Authorization: 'Bearer ' + getToken() },
        success: ({ statusCode, tempFilePath }) => { if (statusCode === 200) avatar.value = tempFilePath }
      })
    }
  } catch {
    profile.value = null
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.avatar { width: 72px; height: 72px; border-radius: 50%; }
</style>
