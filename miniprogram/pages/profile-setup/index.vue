<template>
  <ThemeRoot auth>
    <view class="card">
      <view class="title">完善个人资料</view>
      <AvatarChooser :src="avatarUrl" :disabled="saving" @select="avatarUrl = $event" />
      <form class="mt-16" @submit="save">
        <input v-model="nickname" name="nickname" type="nickname" maxlength="30"
               placeholder="使用微信昵称或手动输入" class="field" :disabled="saving" />
        <button class="btn mt-16" form-type="submit" :disabled="saving">{{ saving ? '保存中' : '保存并进入' }}</button>
      </form>
      <button class="btn btn--secondary mt-16" :disabled="saving" @click="skip">稍后再说</button>
    </view>
  </ThemeRoot>
</template>

<script setup>
import ThemeRoot from '@/components/ThemeRoot.vue'
import AvatarChooser from '@/components/AvatarChooser.vue'
import { ref } from 'vue'
import { api } from '@/utils/api'

const nickname = ref('')
const avatarUrl = ref('')
const saving = ref(false)

async function save(event) {
  event?.preventDefault?.()
  if (saving.value) return
  const chosenNickname = (event?.detail?.value?.nickname ?? nickname.value).trim()
  if (!chosenNickname && !avatarUrl.value) {
    skip()
    return
  }
  saving.value = true
  try {
    const avatar = avatarUrl.value ? await api.upload(avatarUrl.value, 'AVATAR') : null
    await api.updateProfile({
      ...(chosenNickname ? { nickname: chosenNickname } : {}),
      ...(avatar ? { avatar_attachment_id: avatar.id } : {})
    })
    uni.reLaunch({ url: '/pages/index/index' })
  } catch (e) {
    uni.showToast({ title: e.message, icon: 'none' })
  } finally {
    saving.value = false
  }
}

function skip() {
  if (saving.value) return
  uni.reLaunch({ url: '/pages/index/index' })
}
</script>
