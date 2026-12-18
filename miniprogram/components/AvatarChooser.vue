<template>
  <button class="avatar-trigger" :class="{ 'is-portrait': portrait }" open-type="chooseAvatar" :disabled="disabled"
          aria-label="更换头像" @chooseavatar="select($event.detail?.avatarUrl)">
    <slot>
      <image v-if="src" :src="src" class="avatar-preview" mode="aspectFill" />
      <text>{{ src ? '更换头像' : '选择头像' }}</text>
    </slot>
  </button>
</template>

<script setup>
const props = defineProps({ src: String, disabled: Boolean, portrait: Boolean })
const emit = defineEmits(['select'])

// 与后端 ATTACHMENT SPECS.AVATAR 保持一致：仅 jpg/jpeg/png，单文件不超过 5 MB
const AVATAR_EXTS = ['jpg', 'jpeg', 'png']
const AVATAR_TYPES = ['jpeg', 'jpg', 'png']
const AVATAR_MAX_BYTES = 5 * 1024 * 1024

function extOf(path) {
  const clean = String(path || '').split(/[?#]/)[0]
  const name = clean.slice(clean.lastIndexOf('/') + 1)
  const dot = name.lastIndexOf('.')
  return dot > 0 ? name.slice(dot + 1).toLowerCase() : ''
}

function reject(title) {
  uni.showToast({ title, icon: 'none' })
}

function checkSize(path, done) {
  const fs = typeof uni.getFileSystemManager === 'function' ? uni.getFileSystemManager() : null
  if (!fs || typeof fs.getFileInfo !== 'function') return done()
  fs.getFileInfo({
    filePath: path,
    success: (info) => {
      if (Number(info?.size) > AVATAR_MAX_BYTES) return reject('头像不能超过 5 MB')
      done()
    },
    fail: () => done()
  })
}

function verifyType(path, ext, done) {
  if (typeof uni.getImageInfo !== 'function') return done(path)
  uni.getImageInfo({
    src: path,
    success: (info) => {
      const type = String(info?.type || '').toLowerCase()
      if (type && !AVATAR_TYPES.includes(type)) return reject('头像仅支持 jpg/jpeg/png 图片')
      if (ext || !type) return done(path)
      // 微信头像等临时路径可能无扩展名，后端按扩展名校验，这里复制为带正确后缀的临时文件
      const fs = typeof uni.getFileSystemManager === 'function' ? uni.getFileSystemManager() : null
      const userDataPath = (typeof wx !== 'undefined' && wx.env && wx.env.USER_DATA_PATH) || ''
      if (!fs || typeof fs.copyFile !== 'function' || !userDataPath) return done(path)
      const target = `${userDataPath}/ocap-avatar-${Date.now()}.${type === 'png' ? 'png' : 'jpg'}`
      fs.copyFile({ srcPath: path, destPath: target, success: () => done(target), fail: () => done(path) })
    },
    fail: () => reject('无法读取所选图片，请重新选择')
  })
}

function select(path) {
  if (!path || props.disabled) return
  const ext = extOf(path)
  if (ext && !AVATAR_EXTS.includes(ext)) return reject('头像仅支持 jpg/jpeg/png 图片')
  checkSize(path, () => verifyType(path, ext, (readyPath) => emit('select', readyPath)))
}
</script>

<style scoped>
.avatar-trigger { display: flex; flex-direction: column; align-items: center; justify-content: center; background: transparent; color: var(--accent-text); min-height: 88rpx; padding: 0; border: 0; border-radius: 0; overflow: visible; line-height: 1.5; }
.avatar-trigger.is-portrait { background: transparent; padding: 0; border: 0; border-radius: 0; }
.avatar-trigger::after { border: 0; }
.avatar-preview { display: block; width: 64px; height: 64px; border-radius: 50%; margin-bottom: 12px; }
</style>
