<!-- MOD-128 / IFC-327：登录/注册/管理端登录页的品牌外壳（配图栏 + 表单栏）；不渲染任何风格切换入口（REQ-FUNC-078） -->
<template>
  <div class="auth-shell" :class="{ 'auth-shell--layered-neon': layeredNeon, 'auth-shell--layered-aurora': layeredAurora, 'auth-shell--layered-terminal': layeredTerminal }">
    <div class="auth-art" aria-hidden="true">
      <NeonLoginArt v-if="layeredNeon" />
      <AuroraLoginArt v-else-if="layeredAurora" />
      <TerminalLoginArt v-else-if="layeredTerminal" />
      <component :is="art" v-else />
      <TerminalMatrix v-if="themeKey === 'terminal' && !layeredTerminal" />
      <div v-if="!layeredNeon && !layeredAurora && !layeredTerminal" class="auth-art-copy">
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
          <div v-if="layeredNeon || layeredAurora" :class="layeredAurora ? 'aurora-login-intro' : 'neon-login-intro'">
            <p class="neon-login-kicker">WELCOME TO CYBER MAPLE</p>
            <h2>欢迎回家</h2>
            <p class="neon-login-description">登录你的社区，连接每一份关心。</p>
          </div>
          <div v-if="layeredTerminal" class="terminal-login-intro">
            <p class="terminal-login-kicker">IDENTITY VERIFICATION</p>
            <h2>欢迎接入</h2>
            <p class="terminal-login-description">验证身份，连接你的社区空间。</p>
          </div>
          <BrandMark v-if="themeKey !== 'neon' && !layeredAurora && !layeredTerminal" :size="46" />
          <div class="auth-head-text" :class="{ 'auth-head-text--accessible': layeredAurora || layeredTerminal }">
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
import NeonLoginArt from './art/NeonLoginArt.vue'
import AuroraLoginArt from './art/AuroraLoginArt.vue'
import TerminalLoginArt from './art/TerminalLoginArt.vue'

const props = defineProps({
  surface: { type: String, default: 'portal' },
  subtitle: { type: String, default: '' },
  neonArtwork: { type: Boolean, default: false },
  auroraArtwork: { type: Boolean, default: false },
  terminalArtwork: { type: Boolean, default: false }
})

// 用户端读 ocap_theme 对应的 store，管理端读 ocap_admin_theme 对应的 store（互不影响，AC-227-02）
const themeKey = computed(() => (props.surface === 'admin' ? useAdminThemeStore().current : useThemeStore().current))
const art = computed(() => artFor(themeKey.value))
const layeredNeon = computed(() => props.neonArtwork && props.surface === 'portal' && themeKey.value === 'neon')
const layeredAurora = computed(() => props.auroraArtwork && props.surface === 'portal' && themeKey.value === 'bento')
const layeredTerminal = computed(() => props.terminalArtwork && props.surface === 'portal' && themeKey.value === 'terminal')
</script>
