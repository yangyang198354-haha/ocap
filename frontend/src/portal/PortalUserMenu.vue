<template>
  <el-dropdown
    trigger="click"
    placement="bottom-end"
    popper-class="user-menu-popper"
    @command="onCommand"
  >
    <button type="button" class="user-menu-trigger" :title="fullName" :aria-label="fullName + '的账号菜单'">
      <AuthImage :src="auth.me?.profile?.avatar_url" alt="默认头像" :size="28" class="user-menu-avatar" />
      <span class="user-menu-name">{{ displayName }}</span>
      <svg width="10" height="6" viewBox="0 0 10 6" aria-hidden="true">
        <path d="M1 1l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.5" />
      </svg>
    </button>
    <template #dropdown>
      <el-dropdown-menu class="account-menu">
        <li class="account-identity" role="presentation">
          <AuthImage :src="auth.me?.profile?.avatar_url" :size="46" class="user-menu-avatar" />
          <div>
            <strong :title="fullName">{{ displayName }}</strong>
            <small>{{ auth.identitySummary.label }}</small>
          </div>
        </li>
        <el-dropdown-item command="profile">
          <UiIcon name="user" />个人资料
          <svg class="chevron" width="14" height="14" viewBox="0 0 16 16" aria-hidden="true">
            <path d="m6 3 5 5-5 5" fill="none" stroke="currentColor" stroke-width="1.5" />
          </svg>
        </el-dropdown-item>
        <el-dropdown-item divided command="logout" class="account-logout">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true">
            <path d="M10 4H4v16h6M9 12h12m-5-5 5 5-5 5" />
          </svg>
          退出登录
        </el-dropdown-item>
      </el-dropdown-menu>
    </template>
  </el-dropdown>
</template>

<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useHousingStore } from '@/stores/housing'
import UiIcon from './UiIcon.vue'
import { truncateLabel } from '@/layout/labels'
import AuthImage from './parts/AuthImage.vue'

const router = useRouter()
const auth = useAuthStore()
const housing = useHousingStore()

// 昵称为空显示"业主"；超过 12 个字截断，完整名放 title（AC-212-04）
const fullName = computed(() => auth.me?.profile?.nickname || '业主')
const displayName = computed(() => truncateLabel(fullName.value, 12))

async function onCommand(command) {
  if (command === 'logout') {
    await auth.logout()
    housing.$reset()
    router.replace('/login')
    return
  }
  if (command === 'profile') router.push('/me/profile?edit=1')
}
</script>

<style scoped>
.user-menu-trigger { display: inline-flex; align-items: center; gap: 8px; }
.user-menu-avatar { flex: none; }
.account-menu { width: min(242px, calc(100vw - 32px)); padding: 8px; box-sizing: border-box; }
.account-identity {
  display: flex; align-items: center; gap: 12px; padding: 12px; margin-bottom: 6px;
  background: color-mix(in srgb, var(--accent) 10%, transparent);
  border-radius: var(--radius-md); color: var(--text); overflow-wrap: anywhere;
}
.account-identity strong { font-size: 16px; }
.account-identity small { display: block; margin-top: 4px; font-size: 12px; color: var(--accent-text); }
.account-menu :deep(.el-dropdown-menu__item) { gap: 10px; padding: 10px 12px; border-radius: var(--radius-sm); }
.account-menu .chevron { margin-left: auto; color: var(--muted); }
.account-menu :deep(.el-dropdown-menu__item.account-logout) { color: var(--danger); }
.account-menu :deep(.el-dropdown-menu__item.account-logout:focus) { background: var(--danger-bg); color: var(--danger); }
</style>
