<!-- MOD-122：设置密码页（自 Me.vue 原 76-82、245-255 行迁移） -->
<template>
  <div class="page">
    <PageHead v-if="!mobile" title="设置密码" />
    <div class="card">
      <p v-if="mobile && !first" class="muted">首次设置请留空当前密码。修改密码时，先输入原密码。</p>
      <el-input v-if="!first" autocomplete="current-password" v-model="pwd.current" type="password" placeholder="当前密码（首次设置可留空）" show-password />
      <el-input autocomplete="new-password" v-model="pwd.password" type="password" placeholder="新密码（8~64 位，含字母和数字）" show-password style="margin-top: 8px" />
      <el-input autocomplete="new-password" v-model="pwd.confirm" type="password" placeholder="再次输入新密码" show-password style="margin-top: 8px" />
      <el-button type="primary" style="margin-top: 10px" :loading="saving" @click="savePassword">保存密码</el-button>
    </div>
  </div>
</template>

<script setup>
import { inject } from 'vue'
const mobile = inject('mobileAccount', false)
import PageHead from '@/shared/PageHead.vue'
import { reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { meApi } from '@/shared/api'
import { errorText } from '@/shared/format'

defineProps({ first:Boolean })
const emit=defineEmits(['saved','busy'])
const saving=ref(false)
const pwd = reactive({ current: '', password: '', confirm: '' })

async function savePassword() {
  if (saving.value) return
  if (!pwd.password || pwd.password!==pwd.confirm) return ElMessage.error('两次输入的新密码不一致')
  saving.value=true
  emit('busy',true)
  const body = { password: pwd.password, password_confirm: pwd.confirm }
  if (pwd.current) body.current_password = pwd.current
  try {
    await meApi.setPassword(body)
    ElMessage.success('密码已保存')
    emit('saved')
    Object.assign(pwd, { current: '', password: '', confirm: '' })
  } catch (e) {
    ElMessage.error(errorText(e))
  } finally { saving.value=false; emit('busy',false) }
}
</script>
