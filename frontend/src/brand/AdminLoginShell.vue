<!-- 管理端专用登录外壳；复用用户端品牌素材，风格状态独立。 -->
<template>
  <div class="admin-login-shell" :class="themeKey" :data-theme="themeKey">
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
        <symbol id="admin-login-shield" viewBox="0 0 24 24">
          <path d="m12 3 8 3v6c0 5-8 9-8 9s-8-4-8-9V6zM8.5 12l2.5 2.5 4.5-5"/>
        </symbol>
        <symbol id="admin-login-arrow" viewBox="0 0 24 24">
          <path d="M4 12h15m-6-6 6 6-6 6"/>
        </symbol>
        <symbol id="admin-login-back" viewBox="0 0 24 24">
          <path d="M20 12H5m6-6-6 6 6 6"/>
        </symbol>
        <symbol id="admin-login-eye" viewBox="0 0 24 24">
          <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z"/>
          <circle cx="12" cy="12" r="3"/>
        </symbol>
        <symbol id="admin-login-file" viewBox="0 0 24 24">
          <path d="M14 3H5v18h14V8zm0 0v5h5M8 12h8M8 16h6"/>
        </symbol>
        <symbol id="admin-login-people" viewBox="0 0 24 24">
          <circle cx="9" cy="7" r="3"/>
          <path d="M3 21v-4a6 6 0 0 1 12 0v4M16 4a3 3 0 0 1 0 6M18 13a5 5 0 0 1 3 5v3"/>
        </symbol>
        <symbol id="admin-login-book" viewBox="0 0 24 24">
          <path d="M12 5v16M3 3c4-1 7 0 9 2 2-2 5-3 9-2v16c-4-1-7 0-9 2-2-2-5-3-9-2Z"/>
        </symbol>
      </defs>
    </svg>
    <div class="scene" aria-hidden="true">
      <img class="landscape" :src="art.landscape" alt="" fetchpriority="high" decoding="async">
      <img class="glow" :src="art.glow" alt="" decoding="async">
      <svg class="aurora-ribbons" viewBox="0 0 1600 900" preserveAspectRatio="none">
        <defs>
          <linearGradient id="admin-login-ribbon-color" x1="0" y1="1" x2="1" y2="0">
            <stop class="aurora-stop-1"/>
            <stop offset=".32" class="aurora-stop-2"/>
            <stop offset=".64" class="aurora-stop-3"/>
            <stop offset="1" class="aurora-stop-4"/>
          </linearGradient>
          <filter id="admin-login-ribbon-blur" x="-30%" y="-80%" width="160%" height="260%">
            <feGaussianBlur stdDeviation="15"/>
          </filter>
          <linearGradient id="admin-login-ribbon-soft">
            <stop class="aurora-stop-5" stop-opacity=".1"/>
            <stop offset=".48" class="aurora-stop-6"/>
            <stop offset="1" class="aurora-stop-7" stop-opacity=".25"/>
          </linearGradient>
        </defs>
        <g fill="none" filter="url(#admin-login-ribbon-blur)">
          <path d="M-180 420 C180 480 260 50 650 185 S1160 385 1770 45" stroke="url(#admin-login-ribbon-color)" stroke-width="55" opacity=".62"/>
          <path d="M-160 465 C220 540 380 155 720 245 S1310 445 1740 130" stroke="url(#admin-login-ribbon-soft)" stroke-width="26" opacity=".53"/>
        </g>
      </svg>
    </div>
    <div class="page">
      <header class="header">
        <router-link class="site" to="/" aria-label="赛博红枫岭">
          <img class="site-mark" :src="brandLeaf" alt="">
          <span class="site-name">赛博<em>@</em>红枫岭</span>
          <span class="site-divider">
          </span>
          <span class="site-tag">管理平台</span>
        </router-link>
        <span class="header-label">COMMUNITY ADMINISTRATION</span>
      </header>
      <main class="layout">
        <section class="admin-login-hero" aria-labelledby="hero-heading">
          <p class="eyebrow" >{{ themeKey === 'terminal' ? 'COMMUNITY ADMIN TERMINAL' : 'COMMUNITY MANAGEMENT' }}</p>
          <div class="brand" aria-label="赛博红枫岭品牌">
            <div class="leaf">
              <img :src="art.maple" alt="" decoding="async">
            </div>
            <svg class="wordmark" :viewBox="art.view" aria-hidden="true">
              <image :href="art.wordmark" :width="art.width" :height="art.height"/>
            </svg>
          </div>
          <div class="hero-rule">
          </div>
          <h2 id="hero-heading">社区事务，有序共建。</h2>
          <p class="hero-description">让信息公开更清晰，让社区协作更高效。<br>连接每一份关心，做好每一件身边事。</p>
          <div class="console" aria-hidden="true">
            <div class="console-head">
              <span>ADMIN ACCESS TERMINAL</span>
              <span>CYBER@HFL</span>
            </div>
            <p>
              <b>&gt;</b> community.management</p>
            <p>
              <b>&gt;</b> awaiting administrator identification <b class="cursor">▌</b>
            </p>
          </div>
          <div class="modules">
            <span>
              <svg fill="none" stroke="currentColor" stroke-width="1.5">
                <use href="#admin-login-file"/>
              </svg>信息发布</span>
            <span>
              <svg fill="none" stroke="currentColor" stroke-width="1.5">
                <use href="#admin-login-people"/>
              </svg>议事协同</span>
            <span>
              <svg fill="none" stroke="currentColor" stroke-width="1.5">
                <use href="#admin-login-book"/>
              </svg>知识维护</span>
          </div>
        </section>
        <section class="admin-login-card" aria-labelledby="admin-login-heading">
          <div class="card-top">
            <span class="card-kicker">ADMINISTRATOR ACCESS</span>
            <span class="shield">
              <svg fill="none" stroke="currentColor" stroke-width="1.5">
                <use href="#admin-login-shield"/>
              </svg>
            </span>
          </div>
          <h1 id="admin-login-heading">管理后台登录</h1>
          <p class="card-description">欢迎回来，登录你的社区管理工作台。</p>
          <slot />
          <p class="help">账号问题请联系系统管理员</p>
          <div class="card-bottom">
            <router-link to="/" class="portal-link">
              <svg fill="none" stroke="currentColor" stroke-width="1.5">
                <use href="#admin-login-back"/>
              </svg>返回用户端</router-link>
            <span class="access-note">仅限授权管理员</span>
          </div>
        </section>
      </main>
      <footer class="footer">
        <span>赛博红枫岭 · 社区管理平台</span>
        <span>信息公开 / 协同治理 / 知识共建</span>
      </footer>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useAdminThemeStore } from '@/theme/adminStore'
import brandLeaf from './assets/maple-leaf.png'
import './admin-login.css'

const store = useAdminThemeStore()
const themeKey = computed(() => store.current)
const images = import.meta.glob('./art/*-layers/*.png', { eager: true, query: '?url', import: 'default' })
const variants = {
  bento: { dir: 'aurora-layers', view: '1200 440 1130 420', width: 3024, height: 1296 },
  neon: { dir: 'neon-layers', view: '1270 470 1220 440', width: 3216, height: 1376 },
  terminal: { dir: 'terminal-layers', view: '1190 350 1740 630', width: 3136, height: 1344 }
}
const art = computed(() => {
  const spec = variants[themeKey.value] || variants.bento
  const src = file => images[`./art/${spec.dir}/${file}.png`]
  return { ...spec, landscape: src('landscape'), maple: src('maple'), wordmark: src('wordmark'),
    glow: src(themeKey.value === 'terminal' ? 'circuits' : 'glow') }
})
</script>
