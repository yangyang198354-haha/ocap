<template>
  <div class="login-options">
    <div>
      <el-checkbox v-model="agreed">已阅读并同意</el-checkbox>
      <button type="button" @click="$emit('privacy')">《隐私保护》</button>
    </div>
    <el-checkbox v-model="remember">15 天内自动登录</el-checkbox>
  </div>
</template>
<script setup>
defineEmits(['privacy'])
const agreed = defineModel('agreed', { type: Boolean })
const remember = defineModel('remember', { type: Boolean })
</script>
