<template>
  <main class="recovery">
    <header class="card">
      <img :src="images['../../../../miniprogram/static/me/'+theme.current+'.jpg']" alt="">
      <small>赛博红枫</small>
      <h1>找回密码</h1>
      <small>验证邮箱后设置新密码</small>
    </header>
    <slot />
  </main>
</template>
<script setup>
import { useThemeStore } from '@/theme/store'
const theme=useThemeStore()
const images=import.meta.glob('../../../../miniprogram/static/me/*.jpg',{eager:true,query:'?no-inline',import:'default'})
</script>
<style scoped>
.recovery { max-width:540px; margin:auto; padding:calc(16px + env(safe-area-inset-top)) 14px calc(24px + env(safe-area-inset-bottom)) }
header { position:relative; isolation:isolate; overflow:hidden }
header img { position:absolute; inset:0; width:100%; height:100%; object-fit:cover; mask-image:linear-gradient(90deg,transparent 15%,black); z-index:-1 }
h1 { margin:6px 0; font-size:22px }
.recovery :deep(.auth-form-card) { margin-top:14px }
.recovery :deep(label) { display:block; margin:14px 0 7px; font-weight:600 }
.recovery :deep(.row) { display:grid; grid-template-columns:minmax(0,1fr) auto; gap:8px }
.recovery :deep(.el-input__wrapper),.recovery :deep(.el-button) { min-height:46px }
.recovery :deep(.el-input__inner) { font-size:16px }
.recovery :deep(a) { color:var(--accent-text); display:block; line-height:44px }
.recovery :deep([role=alert]) { color:var(--danger) }
.recovery :deep(.muted) { line-height:1.6; margin:0 0 4px !important }
</style>
