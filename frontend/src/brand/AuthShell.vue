<!-- 注册与找回密码保留原配图。用户端、管理端登录共用 LoginShell。 -->
<template>
  <div class="auth-shell">
    <div class="auth-art" aria-hidden="true">
      <component :is="art" />
      <TerminalMatrix v-if="themeKey === 'terminal'" />
      <div class="auth-art-copy">
        <template v-if="themeKey === 'terminal'">
          <TerminalCommands />
        </template>
        <template v-else-if="themeKey === 'neon'">
          <img class="brand-mark" :src="neonMaple" width="240" height="240" alt="" />
          <div class="auth-art-wordmark">
            <h2 class="brand-wordmark">{{ BRAND_NAME }}</h2>
            <p class="auth-art-english">CYBER MAPLE</p>
            <p class="auth-art-tagline">科技驱动社区发展</p>
          </div>
        </template>
        <template v-else>
          <h2>欢迎回来</h2>
          <p class="auth-art-tagline">进入您的智能社区空间</p>
        </template>
      </div>
    </div>
    <div class="auth-panel">
      <div class="auth-card">
        <div class="auth-head" :class="{ 'auth-head--title-only': themeKey === 'neon' && !subtitle }">
          <BrandMark v-if="themeKey !== 'neon'" :size="46" />
          <div class="auth-head-text">
            <h1 class="auth-brand brand-wordmark"><BrandWordmark /></h1>
            <p v-if="subtitle" class="auth-sub">{{ subtitle }}</p>
          </div>
        </div>
        <slot />
      </div>
      <p class="auth-icp">
        <a href="https://beian.miit.gov.cn/" target="_blank" rel="noopener noreferrer">蜀ICP备2026035823号-4</a>
      </p>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useThemeStore } from '@/theme/store'
import { useAdminThemeStore } from '@/theme/adminStore'
import { BRAND_NAME } from './brand'
import BrandMark from './BrandMark.vue'
import BrandWordmark from './BrandWordmark.vue'
import TerminalCommands from './TerminalCommands.vue'
import TerminalMatrix from './TerminalMatrix.vue'
import { artFor } from './art'
import neonMaple from './assets/neon-maple.png'

const props = defineProps({
  surface: { type: String, default: 'portal' },
  subtitle: { type: String, default: '' }
})

// 用户端读 ocap_theme 对应的 store，管理端读 ocap_admin_theme 对应的 store（互不影响，AC-227-02）
const themeKey = computed(() => (props.surface === 'admin' ? useAdminThemeStore().current : useThemeStore().current))
const art = computed(() => artFor(themeKey.value))
</script>
