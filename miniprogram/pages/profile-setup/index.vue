<template>
  <ThemeRoot auth>
    <view class="wb"><view class="wb-card">
      <view class="ui-heading">完善个人资料</view>
      <view class="ui-help">预览社区名片。头像和昵称可在「我的」中修改。</view>
      <AvatarChooser :src="avatarUrl" :disabled="saving" @select="avatarUrl = $event" />
      <view class="ui-label">{{ nickname.trim() || '尚未设置昵称' }}</view>
      <form class="mt-16" @submit="save">
        <input v-model="nickname" name="nickname" type="nickname" maxlength="30"
               placeholder="使用微信昵称或手动输入" class="field" :disabled="saving" />
        <view v-if="issue" class="ui-error">{{ issue }}</view>
        <button class="wb-button main mt-16" form-type="submit" :disabled="saving">{{ saving ? '保存中' : '保存并进入' }}</button>
      </form>
      <button class="btn btn--secondary mt-16" :disabled="saving" @click="skip">稍后再说</button>
    </view></view>
  </ThemeRoot>
</template>

<script setup>
import { shareDestination } from '@/utils/share'
import ThemeRoot from '@/components/ThemeRoot.vue'
import AvatarChooser from '@/components/AvatarChooser.vue'
import { ref } from 'vue'
import { api } from '@/utils/api'

const issue=ref('')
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
  issue.value=''
  saving.value = true
  try {
    const avatar = avatarUrl.value ? await api.upload(avatarUrl.value, 'AVATAR') : null
    await api.updateProfile({
      ...(chosenNickname ? { nickname: chosenNickname } : {}),
      ...(avatar ? { avatar_attachment_id: avatar.id } : {})
    })
    uni.reLaunch({ url: shareDestination() })
  } catch (e) {
    issue.value=e.message || '保存失败，可重试或稍后完善'
    uni.showToast({title:issue.value,icon:'none'})
  } finally {
    saving.value = false
  }
}

function skip() {
  if (saving.value) return
  uni.reLaunch({ url: shareDestination() })
}
</script>
