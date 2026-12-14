<template>
  <view>
    <image v-if="src" :src="src" class="avatar-preview" mode="aspectFill" />
    <view class="row">
      <button class="btn btn--secondary btn--compact" open-type="chooseAvatar" :disabled="disabled"
              @chooseavatar="select($event.detail?.avatarUrl)">选择微信头像</button>
      <button class="btn btn--secondary btn--compact" :disabled="disabled" @click="chooseAlbum">从相册选择</button>
      <button v-if="filePicker" class="btn btn--secondary btn--compact" :disabled="disabled"
              @click="chooseFile">从微信文件选择</button>
    </view>
  </view>
</template>

<script setup>
const props = defineProps({ src: String, disabled: Boolean })
const emit = defineEmits(['select'])
const filePicker = uni.chooseMessageFile ? uni : (typeof wx !== 'undefined' && wx.chooseMessageFile ? wx : null)

function select(path) {
  if (path && !props.disabled) emit('select', path)
}

function reportFailure(error) {
  if (!error?.errMsg?.includes('cancel')) {
    uni.showToast({ title: '无法选择图片，请重试', icon: 'none' })
  }
}

function chooseAlbum() {
  if (props.disabled) return
  const options = { count: 1, sourceType: ['album'], sizeType: ['compressed'], fail: reportFailure }
  if (uni.chooseMedia) {
    uni.chooseMedia({ ...options, mediaType: ['image'], success: (result) => select(result.tempFiles?.[0]?.tempFilePath) })
  } else {
    uni.chooseImage({ ...options, success: (result) => select(result.tempFilePaths?.[0]) })
  }
}

function chooseFile() {
  if (props.disabled) return
  filePicker?.chooseMessageFile({
    count: 1, type: 'image', fail: reportFailure,
    success: (result) => select(result.tempFiles?.[0]?.path)
  })
}
</script>

<style scoped>
.avatar-preview { display: block; width: 64px; height: 64px; border-radius: 50%; margin-bottom: 12px; }
</style>
