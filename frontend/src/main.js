import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import 'element-plus/dist/index.css'
import 'element-plus/theme-chalk/dark/css-vars.css'
import App from './App.vue'
import router from './router'
import './shared/style.css'
import './theme/generated/themes.css'
import './theme/dark-surfaces.css'
import './brand/brand.css'
import './brand/auth-layout.css'
import './brand/auth-motion.css'
import './shared/buttons.css'
import './brand/neon-login.css'
import './brand/aurora-login.css'
import './brand/terminal-login.css'
import './shared/typography.css'
import './portal/portal.css'
import './layout/dashboard.css'
import './layout/community.css'
import './layout/personal.css'
import './admin/admin.css'
import { detectLowEnd } from './theme/apply'

const app = createApp(App)
app.use(createPinia())
app.use(router)
app.use(ElementPlus, { locale: zhCn })
detectLowEnd()
try {
  document.documentElement.classList.toggle('reduce-portal-motion',localStorage.getItem('ocap_reduce_motion') === '1')
} catch { /* 设备存储不可用时沿用系统设置 */ }
app.mount('#app')
