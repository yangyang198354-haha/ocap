<!-- 管理端专用登录外壳；复用用户端品牌素材，风格状态独立。 -->
<template>
  <LoginShell surface="admin" :wide="wide">
    <svg class="icon-defs" aria-hidden="true" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <symbol id="admin-login-user" viewBox="0 0 24 24">
          <circle cx="12" cy="8" r="3.4"/>
          <path d="M5 21v-3a7 7 0 0 1 14 0v3"/>
        </symbol>
        <symbol id="admin-login-lock" viewBox="0 0 24 24">
          <rect x="5" y="10" width="14" height="11" rx="2"/>
          <path d="M8 10V7a4 4 0 0 1 8 0v3M12 14v3"/>
        </symbol>
        <symbol id="admin-login-arrow" viewBox="0 0 24 24">
          <path d="M4 12h15m-6-6 6 6-6 6"/>
        </symbol>
        <symbol id="admin-login-eye" viewBox="0 0 24 24">
          <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z"/>
          <circle cx="12" cy="12" r="3"/>
        </symbol>
      </defs>
    </svg>
    <slot />
  </LoginShell>
</template>

<script setup>
import LoginShell from './LoginShell.vue'
import { useIsWide } from '@/layout/useBreakpoint'
const wide = useIsWide()
</script>
