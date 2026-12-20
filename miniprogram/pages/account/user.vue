<template>
  <ThemeRoot hide-tabs>
    <view class="public-page">
      <image class="city" :src="'/static/profile/' + theme.current + '.png'" mode="scaleToFill" aria-hidden="true" />
      <view v-if="loading" class="profile-state">加载中…</view>
      <view v-else-if="failure" class="profile-state">
        <view>{{ failure }}</view>
        <button class="btn btn--secondary mt-16" @click="load">重试</button>
      </view>
      <view v-else-if="!profile" class="profile-state">用户不存在或已注销</view>
      <view v-else class="name-card">
        <view class="portrait">
          <image v-if="avatar" class="avatar" :src="avatar" mode="aspectFill" role="button"
                 aria-label="放大头像" @click="previewAvatar" @error="avatar = ''" />
          <text v-else class="initial">{{ initial }}</text>
        </view>
        <view class="nickname">{{ nickname }}</view>
        <view class="identity-badge">
          <view class="shield" :style="icons.shield" aria-hidden="true" />
          <text>{{ profile.identity?.label || '游客' }}</text>
        </view>
        <view v-if="realName" class="real-name">
          <text class="real-value">{{ realName }}</text>
          <view class="verified"><text class="check">✓</text>已实名认证</view>
        </view>
        <view v-if="signature" class="signature">
          <view class="divider" aria-hidden="true">
            <view class="rule" /><view class="leaf" :style="leafStyle" /><view class="rule" />
          </view>
          <text class="signature-text" selectable>{{ signature }}</text>
        </view>
      </view>
    </view>
  </ThemeRoot>
</template>

<script setup>
import { computed, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import ThemeRoot from '@/components/ThemeRoot.vue'
import { api } from '@/utils/api'
import { mediaUrl, getToken } from '@/utils/http'
import { useAccountTheme } from '@/utils/accountTheme'

const { theme, icons, accent } = useAccountTheme()
const profile = ref(null)
const avatar = ref('')
const loading = ref(true)
const nickname = computed(() => profile.value?.nickname?.trim() || '未设置昵称')
const initial = computed(() => Array.from(nickname.value)[0])
const realName = computed(() => profile.value?.real_name?.trim())
const signature = computed(() => profile.value?.signature?.trim())
const leafStyle = computed(() => {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="${accent.value}"><path d="M12 1l2.3 5.2 3.2-1.4-1.3 7 3.6-3.2.9 2.2 3-.5-1.4 4 1.1.7-6.6 4 1.1 1.5-5.3-1V23h-1.2v-3.5l-5.3 1L7.2 19 .6 15l1.1-.7-1.4-4 3 .5.9-2.2 3.6 3.2-1.3-7 3.2 1.4z"/></svg>`
  return { backgroundImage: 'url("data:image/svg+xml,' + encodeURIComponent(svg) + '")' }
})

function previewAvatar() {
  if (avatar.value) uni.previewImage({ current: avatar.value, urls: [avatar.value] })
}

function loadAvatar(source) {
  if (!source || !uni.downloadFile) return
  uni.downloadFile({
    url: mediaUrl(source),
    header: /^https?:\/\//i.test(source) ? {} : { Authorization: 'Bearer ' + getToken() },
    success: ({ statusCode, tempFilePath }) => {
      if (statusCode === 200) avatar.value = tempFilePath
    }
  })
}

const userId=ref(null), failure=ref('')
onLoad(query=>{ userId.value=query?.id; return load() })
async function load() {
  loading.value=true
  failure.value=''
  if (!userId.value) {
    loading.value = false
    return
  }
  // 两种视角共用公开资料。是否显示实名完全由公开接口决定。
  try {
    profile.value = await api.userProfile(userId.value)
  } catch (e) {
    if (e.status!==404 && e.code!=='NOT_FOUND') failure.value='名片暂时无法查看'
    profile.value = null
  } finally {
    loading.value = false
  }
  if (!profile.value) return
  uni.setNavigationBarTitle({ title: profile.value.is_self ? '主页预览' : '个人主页' })
  loadAvatar(profile.value.avatar_url)
}
</script>

<style scoped>
.public-page { position: relative; box-sizing: border-box; min-height: calc(100vh - 1rpx); padding: 372rpx 42rpx calc(72rpx + env(safe-area-inset-bottom)); background: var(--bg); }
.city { position: absolute; inset: 0 0 auto; width: 100%; height: 708rpx; pointer-events: none; }
.name-card, .profile-state { position: relative; border-radius: var(--public-radius,var(--radius-lg)); background: var(--public-card,var(--surface)); border: 1px solid var(--public-border,var(--line)); box-shadow: var(--public-shadow,none); text-align: center; }
.profile-state { padding: 60rpx 24rpx; color: var(--muted); }
.name-card { padding: 0 46rpx 66rpx; overflow-wrap: anywhere; }
.name-card::before, .name-card::after { content: ""; position: absolute; width: 32rpx; height: 32rpx; border: solid var(--accent-text); border-width: var(--public-corner,0) 0 0 var(--public-corner,0); top: -1px; left: -1px; border-radius: 10rpx 0 0; }
.name-card::after { top: auto; left: auto; bottom: -1px; right: -1px; transform: rotate(180deg); }
.portrait { width: 196rpx; height: 196rpx; padding: 10rpx; margin: -118rpx auto 34rpx; border-radius: 50%; background: var(--public-avatar-ring,var(--surface)); box-shadow: var(--public-avatar-shadow,none); }
.avatar, .initial { display: block; width: 100%; height: 100%; border-radius: 50%; }
.initial { line-height: 196rpx; font-size: 78rpx; background: var(--profile-badge,var(--glass)); color: var(--accent-text); }
.nickname { font-size: 48rpx; line-height: 1.5; font-weight: 700; letter-spacing: 2rpx; }
.identity-badge, .verified, .real-name, .divider { display: flex; justify-content: center; align-items: center; }
.identity-badge { display: inline-flex; margin-top: 16rpx; gap: 10rpx; font-size: 26rpx; padding: 9rpx 24rpx; font-weight: 600; color: var(--accent-text); background: var(--public-badge,var(--profile-badge,var(--glass))); border-radius: var(--profile-action-radius,var(--radius-btn)); }
.shield, .leaf { width: 32rpx; height: 32rpx; background-size: contain; background-repeat: no-repeat; flex: none; }
.real-name { margin-top: 42rpx; gap: 20rpx; }
.real-value { font-size: 30rpx; font-weight: 600; min-width: 0; }
.verified { color: var(--success); gap: 10rpx; border-left: 1px solid var(--line); padding-left: 20rpx; font-size: 24rpx; flex: none; }
.check { background: var(--success); color: var(--bg); width: 28rpx; height: 28rpx; line-height: 28rpx; border-radius: 50%; font-size: 20rpx; }
.divider { margin: 48rpx 0 36rpx; gap: 26rpx; }
.rule { flex: 1; height: 1px; background: var(--line); }
.leaf { width: 42rpx; height: 42rpx; }
.signature-text { display: block; font-size: 30rpx; color: var(--public-signature,var(--muted)); line-height: 1.95; white-space: pre-wrap; word-break: break-all; }
</style>
