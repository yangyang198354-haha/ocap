<template>
  <div class="login-options">
    <div>
      <el-checkbox v-model="agreed">已阅读并同意</el-checkbox>
      <PrivacyReader compact />
    </div>
    <el-checkbox v-model="remember">15 天内自动登录</el-checkbox>
  </div>
</template>
<script setup>
import PrivacyReader from '@/shared/PrivacyReader.vue'
const agreed = defineModel('agreed', { type: Boolean })
const remember = defineModel('remember', { type: Boolean })
</script>
